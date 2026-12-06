---
gmd: "0.1"
id: task-24.7-distribution
title: "Task 24.7: distribution — a marketplace file in the public repo, the deploy tree's mod loaded through CLAUDE_CODE_PLUGIN_DIRS, the plugin `rmx` carrying the hooks module only and never a rule or a CLAUDE.md, the release version rendered into the mod by modgen, the first of two same-named copies loading, and the deploy steps rewritten in the release skill"
tags: [task, plan-24, mod, distribution, marketplace, deploy, release]
metadata:
  node_type: task
  status: approved
  created: 2026-10-20
  updated: 2026-12-06
---

# Task 24.7: distribution {#root}

> Plan: [[plan-24-mod-transport]]
> Status: Approved by the user 2026-11-30 (L365); revised for build 2026-12-05
> ([[#rev-2026-12-05]]: every cited name checked against master `235132e3` (24.5 merged), 24.5's
> B3 folded as R7, what Claude Code 2.1.337 changes, the RED list). The user's answers are
> applied (L361: Q133, Q134).
> Open: re-probe row 22 and the rows proposed in [[#rev-reprobe]] (the lead's); the questions in
> [[#rev-questions]]. Re-specified 2026-11-29 ([[#cut]]); the r3 text is at master `0044a4e3`.
> Depends on: [[task-24.5-mod-core]] (the loadable mod), [[task-24.6-context-and-observation]]
> (the deploy carries the event map and the stand-down marker together).
> Feeds: 24.8. Critical path (L357): yes (the release and deploy path).

rel: part-of -> [[plan-24-mod-transport]]
rel: depends-on -> [[task-24.5-mod-core]]
rel: depends-on -> [[task-24.6-context-and-observation]]
rel: implements -> [[exploration-claude-code-mod-transport#distribution]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#dist-rules-stay]]
rel: derives-from -> [[plan-24-mod-transport#reprobe]]
rel: related-to -> [[feedback_deploy_tree_is_the_runtime]]
rel: related-to -> [[feedback_deploy_tree_copy_only_under_grant]]
rel: related-to -> [[feedback_push_from_dev_not_deploy]]

## Why {#why}

D5: "distribution should allow for both". A person installs a tagged release from the public
repo with one line; this workstation runs the exact build its daemons run, from the deploy
tree. If both load, the engine loads one and says so. ADR 0007 then fixed what a plugin can
carry at all: never a path-scoped rule or a `CLAUDE.md`, so `rmx install-hooks` stays the
installer of record and the plugin is a carrier beside it, not its replacement. {#why-lead}

## Decisions {#decisions}

| # | decision | reason |
|---|----------|--------|
| d1 | The plugin is named `rmx`. `.claude-plugin/marketplace.json` at the REPO ROOT: marketplace name `tangentland`, one entry `{ "name": "rmx", "source": "./mod" }` with no `version` (q3), plus whatever else `claude plugin validate` requires of a marketplace on the engine in use (RED records it). The install line is `claude plugin install rmx --marketplace tangentland/refmatrix` (`-s user \| project \| local`, default user); the installed copy's id is `rmx@tangentland` | the user, L361 (Q133): "the namespace should be rmx: not refmatrix"; the mod stays in `mod/` beside the Python it is generated from; 2.1.337's `claude plugin install --help`: `--marketplace <source>` adds the marketplace in user settings first ([[#rev-table]] row 5) |
| d2 | **The plugin carries the hooks module and the tools it registers, and nothing else: never rules or a `CLAUDE.md`, and in plan-24 no skill, command or agent.** Commands stay installer-generated under their bare names. Skills may move into the plugin in the mod work: a plugin skill takes a local overlay through `skill.prompt`, also when an agent preloads it ([[plan-24-mod-transport#reprobe]] rows 27, 28) | the user, L361 (Q133): "1 makes sense, but if the skills have local override capability like our current agent definitions I could see adding them to the plugin"; plan D8, D10 |
| d3 | **Agents: H1.c's installed files stay until the switch; the target is mod-registered agents** (core + the project's `.local.md` overlay, `skills:` rebuilt from the current stacks and practices at `session.start`), named `rmx:<role>` without the `ch-` prefix. Probes 1 to 3 read yes headless (rows 29 to 31). The registration and the rename are the mod work's and are specified there ([[plan-24-mod-transport#agents]]); this task builds neither | the user, L361 (Q134); plan D11 |
| d4 | The workstation loads the deploy copy through `CLAUDE_CODE_PLUGIN_DIRS` in the USER settings' `env` block (`$CLAUDE_CONFIG_DIR/settings.json`, else `~/.claude/settings.json`), written by `rmx mod enable`, backed up and diffed, on the user's go. It then loads in every session this user starts, in every project (q7) | 2.1.337, read from the engine's code (row N3 probes it): the variable is read from the process env or the user settings' `env` only, never a project's; it is split on the path separator, each entry absolute or `~`-led; each folder loads as `--plugin-dir` does, as `rmx@inline` |
| d5 | Double load: the engine loads only the first plugin of a name (batch 2 #p6; 2.1.337 logs "another plugin of that name loads first (a managed one, or an earlier source)"). Which wins between an INSTALLED copy and a `CLAUDE_CODE_PLUGIN_DIRS` or `--plugin-dir` copy is row 22 of the re-probe. If the installed copy can win, `rmx mod enable` refuses while a marketplace install of `rmx` is enabled and names the command that disables it. Which copy served a session is d8's provenance, which `rmx mod status` shows | D5 says the deploy copy wins; the engine decides load order, so the guard is in the operator command, and the record says afterwards what loaded |
| d6 | `mod/.claude-plugin/plugin.json`'s `version` and `mod/src/version.ts`'s `MOD_VERSION` are the rmx version, RENDERED by `modgen` from `pyproject.toml` (R7; 24.5 B3). The handshake compares verb-schema hashes (24.5 d3), not versions. Packaged instruction files keep their own versions (L241); the plugin holds none of them under d2 | the mod is code released with rmx, not a packaged instruction; one hand edit per release, not three |
| d7 | A release is a commit on `master` with the bumped version and a `modgen --write`, tagged `v<version>` (the repo's form: `v0.90.4`, `v0.91.0`; q4); the user pushes `main` and the tag | the user pushes (CLAUDE.md); a marketplace install reads the default branch |
| d8 | Each mod request carries `X-Rmx-Mod-Version` (`MOD_VERSION`) and `X-Rmx-Mod-Provenance` (this copy's plugin id: `rmx@inline` or `rmx@tangentland`; q5). The store's and the hub's verb hosts log them in 24.2 R9's `cli.log` row (built: `verbs_host.py:768`, the hub's under the global store); `rmx mod status` reads the newest per session | the CLI cannot read the engine; the rows are the durable place that says which mod build, from which copy, serves a session |
| d9 | The operator surface is `rmx mod status \| enable \| disable` (`--json` on status, `--dry-run` on the two writers): a CLI-only operator command in `INTERNAL_CLI`, as `rmx switch` is (L423), its logic in `src/refmatrix/modctl.py` (q1) | a verb is a model tool (an MCP tool and `mcp__rmx__<t>`) or a mod engine call, served by the daemon; this command writes the user's Claude Code settings, so only the operator runs it, in their own process. "Every capability an agent can call is a verb first" does not reach it |
| d10 | The plugin tree is the hooks module and nothing else: top level `.claude-plugin/`, `hooks/` (`hooks.json` holding `modules` only), `src/`, `tests/`, `types/`; no `CLAUDE.md` anywhere under it; no `.mcp.json`. `modgen --check` reports anything else, naming the path (q8) | d2, [[refmatrix/adr-0007-instruction-architecture#dist-rules-stay]]: the commit gate sees a stray component, not only the suite |
| d11 | The mod's `userConfig` knobs (24.5 d14) are per user and per copy id: `pluginConfigs["rmx@inline"].options` for the deploy copy, `pluginConfigs["rmx@tangentland"].options` for an install, read from user, `--settings` or managed settings and never from project settings. `rmx mod enable` writes no option; `status` shows the deploy copy's | 2.1.337 ([[mod-probe-batch4-results#ac8]]; the probe-facts memory, `#options`) |

## Requirements {#requirements}

1. **R1, the marketplace file (d1).** `claude plugin validate` on the repo root's marketplace
   exits 0 and its `--json` report names the marketplace and its `rmx` entry; `claude plugin
   validate mod` (24.4 R7) still exits 0. The help on 2.1.337 says it validates "a plugin or
   marketplace manifest, or the skills, agents, and commands in a directory": if the run at the
   root also reads the repo's `.claude/` and fails on it, the manifest's own path is the form
   (RED records which form exits 0 for the right reason). {#r1}
2. **R2, the install path.** README gains a section after `## Install` (`README.md:100`): d1's
   line and its scopes; the mod needs a local `rmx` (it spawns the project's `rmx` when the
   daemon is absent, D4), a running hub for global memory, and `rmx install-hooks --apply` in each
   project as before, since the plugin installs no rule, skill, command or agent (d2); where the
   knobs are read (d11); R4's rule. {#r2}
3. **R3, `rmx mod` (d4, d9).** One module, `src/refmatrix/modctl.py`; the CLI member is a thin
   adapter. The settings file is `$CLAUDE_CONFIG_DIR/settings.json`, else
   `~/.claude/settings.json`; the deploy folder is `upgrade.deploy_root() / "mod"`.
   - `status` (`--json`): the file read; its `env.CLAUDE_CODE_PLUGIN_DIRS` and the calling
     process's, each or null; whether the setting names the deploy folder (entries compared
     resolved); `deploy_root()` and its `mod/.claude-plugin/plugin.json` version, or the reason
     there is none; the deploy copy's options (d11); every true `enabledPlugins` key `rmx@<m>`
     with `m` other than `inline`, in the user settings and the current project's
     `.claude/settings.json` and `.claude/settings.local.json`, with its scope (R4); and, from
     this store's `.refmatrix/cli.log` and the global store's (the hub's rows), the newest
     `invocation: "mod"` row of each of the 10 most recent sessions (`session`, `ts`,
     `mod_version`, `mod_provenance`, which log). A cwd with no store reads the global log
     alone and says so; no row reads "no mod request seen in these logs", never "no mod" (an
     append failure is not counted: `telemetry.py:422`).
   - `enable`: the value becomes the old entries, in order, then the deploy folder, joined by
     `os.pathsep`; already present (resolved) → exit 0, nothing written. The file is backed up
     before the write (q2), written atomically (a temporary file in the same directory, then
     `os.replace`; the mode kept; a symlinked file written at its target), after a re-read that
     refuses when the bytes changed since the first read (a live session writes the same
     file). It prints the unified diff of the file and the backup's path. `--dry-run` prints
     the diff and writes nothing.
   - `disable`: the inverse: every entry resolving to the deploy folder leaves; an empty value
     removes the key, and an `env` left empty is removed; same backup, write and diff.
   - The only path either writer ever adds is `<deploy_root()>/mod`, never the tree the command
     runs from. No deploy tree, a deploy tree with no `mod/.claude-plugin/plugin.json`, or a
     settings file that is not a JSON object → exit 1, stderr naming the reason, nothing written.
     This is the only rmx command that writes the user's Claude Code settings (`install-hooks`
     prints the user-scope snippet: `hooks.py:2389`). {#r3}
4. **R4, first wins (d5).** README and the release skill state that two plugins named `rmx`
   never both load and that `rmx mod status` names the copy that served each session. Probe
   row 22 (user, project and local scope) and N5 are recorded before this task merges. If an
   installed copy can win, `rmx mod enable` refuses while R3's `enabledPlugins` scan finds one,
   naming `claude plugin disable rmx@<m> -s <scope>`. A project-scope install in another project
   is not seen at enable time; it is seen afterwards in that project's sessions' provenance (q6).
   {#r4}
5. **R5, the deploy steps live in one place: the `release-deploy` skill** (I1.d; Q57 = b).
   `#checklist-release` step 1: bump the pair (`pyproject.toml`, `src/refmatrix/__init__.py`),
   then `python -m refmatrix.modgen --write` under the dev interpreter, the two mod files in the
   same commit; a new step: tag the release commit `v<version>`, the user pushes `main` and the
   tag (d7). `#checklist-deploy`, after the relaunch: `rmx mod status` shows the deploy tree's new
   version, and a live session takes it as row N4 shows (a reload on the folder change, or the
   next session); a dev copy under `--plugin-dir` beside the enabled deploy copy is a same-name
   pair (N5). The compiled `.claude/rmx-instructions.json` is regenerated by `rmx install-hooks
   --apply` in the same commit, and the skill stays under its 10,000 B limit. `CLAUDE.md`, the
   profile and `workflow/ORCHESTRATION.md` are not edited for it. {#r5}
6. **R6, what the mod work adds here (not built in plan-24).** When skills or agents move to
   the plugin (d2, d3), `rmx install-hooks` stands down for exactly the components the plugin
   carries and `--check` reports them as `carried by the plugin`, never as missing; a
   plugin-carried skill is a generated copy of `src/refmatrix/templates/`, under `--check`;
   and `--check` reports an installed rule whose pack version differs from the live plugin's
   ([[refmatrix/adr-0007-instruction-architecture#dist-rules-stay]]). Specified with the mod
   work ([[plan-24-mod-transport#mod-work]]). {#r6}
7. **R7, the release version rendered (d6, d8, d10; 24.5 B3).** `modgen.render(registry=None,
   release=None)` also renders `.claude-plugin/plugin.json` (the repo's committed manifest,
   read from `MOD_DIR` whatever `--mod-dir` names, with `version` set to `release`, written as
   `json.dumps(indent=2, ensure_ascii=False)` plus a newline; every other key stays 24.5 R14's,
   hand-authored) and `src/version.ts` (`// GENERATED by python -m refmatrix.modgen from
   pyproject.toml — do not edit`, then `export const MOD_VERSION = '<release>'`). `release`
   defaults to `pyproject.toml`'s `version` at `REPO`; a missing file or line fails generation
   naming it. `CLIENT_TS` sends d8's two headers on every request (sync, submit, poll).
   `--check` reports either version file at another version or format with its diff, and d10's
   tree check. The importers of `version.ts` are unchanged. {#r7}

## Acceptance criteria {#acceptance}

1. **AC-1 (R1, R7, d6).** The marketplace validates (R1's form) with its report naming `rmx`,
   run where 24.4 R7 runs its gates (`tests/test_mod_gates.py`: it needs `claude`; row 26); a
   copy whose entry names a missing source exits 1. `modgen --check` exits 1 naming
   `plugin.json` or `version.ts` when either is at another version, and `render(release=X)`
   differs from `render()` in exactly those two files. {#ac-1}
2. **AC-2 (R3).** Through the CLI (`python -m refmatrix.cli mod …` under the dev interpreter)
   against a fixture `HOME` (`mkdtemp`), with `CLAUDE_CONFIG_DIR` set to the fixture's `.claude`
   and `RMX_DEPLOY_ROOT` and `CLAUDE_CODE_PLUGIN_DIRS` removed from the child's environment:
   `enable` writes the variable into the `env` block with the other keys kept, appends after an
   existing entry with `os.pathsep`, backs up first, and prints the diff (`--dry-run`: the diff,
   no write); a second `enable` writes nothing; `disable` restores the previous value (absent:
   the key gone, an emptied `env` gone); run by the dev tree's interpreter it writes the
   fixture's `<deploy_root()>/mod`, never the repo's; no deploy tree, no `mod/` manifest in it,
   or a settings file that is not a JSON object → exit 1 naming the reason, nothing written;
   `CLAUDE_CONFIG_DIR` moves the file. No test reads or writes the real user settings (the
   module's autouse fixture builds that environment). {#ac-2}
3. **AC-3 (R4).** Probe row 22 holds a result for user, project and local scope and N5 for a
   `--plugin-dir` dev copy; `status` lists an enabled `rmx@tangentland` in user and project
   settings; if an installed copy can win, `rmx mod enable` against those fixture settings
   refuses and names the disabling command. {#ac-3}
4. **AC-4 (d2, d8, d10).** `modgen --check` passes the committed plugin tree and fails, naming
   the path, on a copy holding any of `rules/x.md`, `src/CLAUDE.md`, `skills/`, `commands/`,
   `agents/`, `.mcp.json`, or a `hooks` key in `hooks.json`. Every request `client.ts` sends
   carries both headers; a request with them leaves them in its `cli.log` row and one without
   reads `null`; `rmx mod status --json` reports the newest version and provenance of each
   recent session from those rows. {#ac-4}
5. **AC-5 (R5).** `./scripts/lint-gmd.sh` is clean; the release skill's `#checklist-release`
   names `modgen --write` and the tag, its `#checklist-deploy` names `rmx mod status`, and it is
   under 10,000 B; `rmx install-hooks --check` is clean on the dev tree. {#ac-5}

## Tests and files {#files}

A new behaviour file for the operator command, `tests/test_mod_operator.py`, under a fixture
`HOME`; the gates extend 24.4's and 24.5's files ([[#red-list]]). The first `rmx mod enable` on
this workstation changes the user's Claude Code settings: it is the lead's step, announced,
`--dry-run` first, at the user's window. {#test-strategy}

| file | change |
|---|---|
| `.claude-plugin/marketplace.json` | new (R1, d1) |
| `src/refmatrix/modgen.py`; `mod/.claude-plugin/plugin.json`, `mod/src/version.ts`, `mod/src/generated/client.ts` (rendered) | R7: the version from `pyproject.toml`, d8's headers, d10's tree check |
| `mod/src/` (the route's call options, the handshake) | d8: the provenance value passed to `callVerb` (q5) |
| `src/refmatrix/modctl.py` (new), a `src/refmatrix/cli/` member (ADR 0006, `tools/split_maps/cli.json`), `src/refmatrix/verbs.py` `INTERNAL_CLI` | R3, d9 (q1) |
| `docs/ARCHITECTURE.md` (the CLI tree, `scripts/gen-cli-tree.py`) | the new command, rendered |
| `README.md`, the `release-deploy` skill, `.claude/rmx-instructions.json` (regenerated) | R2, R4, R5 |
| `scripts/check-generated.sh` (its comment) | `modgen --check`'s new outputs |
| not changed: `src/refmatrix/httpsock.py`, `src/refmatrix/telemetry.py`, `workflow/ORCHESTRATION.md` | 24.2 built d8's host half; R5 |

## Cut on 2026-11-29 {#cut}

| r3 item | why it left |
|---|---|
| "one version for rmx and the mod" as the handshake (d5) | per-file versions (L241); the handshake is the schema hash |
| the deploy section in `CLAUDE.md` and `PROJECT_PROFILE.md` (R6) | the release skill replaced that text (I1.d); I1.h shrinks both files |
| the `claude -p` and desktop-host paragraph (R7) | the facts are rows 14 and 20 of the re-probe; the README says what they read at build time |
| pinning the marketplace entry to a tag (d7) | an unconfirmed field; the default-branch rule stands |

New since r3: d1's name, d2, d3, R6 and AC-4's guard, from ADR 0007 and the user's answers
(L361). {#cut-new}

## Revision 2026-12-05 (for build: 24.5 merged, B3, Claude Code 2.1.337, the RED list) {#rev-2026-12-05}

rel: derives-from -> [[ledger-rulings#rulings]]
rel: depends-on -> [[task-24.5-mod-core#rev-2026-12-04]]
rel: depends-on -> [[impl-task-24.5-mod-core#open]]
rel: derives-from -> [[mod-probe-batch4-results]]
rel: derives-from -> [[mod-probe-batch5-results]]
rel: related-to -> [[reference_claude_code_mod_probe_facts_2_1_337]]
rel: depends-on -> [[refmatrix/adr-0006-module-layout-and-layering]]

L476 runs plan-24 in order; this is 24.7's revision for build (arch-247), as 24.5's and 24.6's
were. Every name, file, field and command the spec cites was checked with `rg -n` over `src/`,
`mod/`, `tests/`, `scripts/`, `.claude/` and the docs at `235132e3` (master, 0.91.0, 24.5
merged). The engine facts come from the probe records, the 2.1.337 probe-facts memory, and the
2.1.337 CLI's own help; a fact marked "code-read" was read from the engine's bundled code and
is not a probe (each has a re-probe row). Orientation: the memory recall found the 2.1.304,
2.1.332 and 2.1.337 probe facts and nothing on distribution itself; the `generated-config`
family holds no row on the mod's manifest, and bug-512 (the rendered CLI tree, which a new
command moves) is the one sibling. A row marked ARCH-DRIFT is in another owner's text and is
not edited here. {#rev-lead}

| # | kind | point | at `235132e3` | change |
|---|---|---|---|---|
| 1 | drift | d6: `plugin.json`'s `version` "written by `modgen`" | `modgen.render` (`modgen.py:149`) renders `src/generated/*` only; `plugin.json:3` and `src/version.ts:5` are hand-written `0.91.0`, held equal to `pyproject.toml` by `test_mod_gates.py:230` | R7: modgen renders both |
| 2 | B3 (24.5 rev row B3) | the release bump | a bump edits `pyproject.toml` and `src/refmatrix/__init__.py` (the skill's step 1; `test_version_single_source.py:35`) and, since 24.5, `plugin.json` and `version.ts` by hand | R7, R5: of the mod's version places only `pyproject.toml` is edited; `modgen --write` renders the other two; `render(release=)` makes the property testable. `__init__.py` stays the Python pair's second file (not the mod's) |
| 3 | drift | R5: "`workflow/ORCHESTRATION.md` `#release` step 3 gain…" | `#release` (`ORCHESTRATION.md:110`) is one paragraph pointing at the skill; it has no steps | R5: the skill alone; ORCHESTRATION not edited |
| 4 | ARCH-DRIFT | `PROJECT_PROFILE.md:70`: "the hub and fleet steps of `workflow/ORCHESTRATION.md` `#release` step 3" | no such step; they are the skill's `#checklist-deploy` 5, 6 | the lead's (the profile); not edited here (R5) |
| 5 | drift | d1, R2: `/plugin install rmx --marketplace tangentland/refmatrix` | 2.1.337 `claude plugin install --help`: `--marketplace <source>` ("A marketplace not added yet is added first, in user settings"), `-s user\|project\|local`; the in-session `/plugin` form with the flag is not documented | d1: `claude plugin install rmx --marketplace tangentland/refmatrix`; the id `rmx@tangentland` |
| 6 | drift | R1: "`claude plugin validate .` … reads it, the manifest and the hooks module in one run" | 2.1.337 help: "a plugin or marketplace manifest, or the skills, agents, and commands in a directory"; the root also holds `.claude/` | R1, AC-1: the marketplace's report names `rmx`; `validate mod` stays 24.4's gate (`test_mod_gates.py:71`) |
| 7 | drift | d7: tagged `v<version>` | tags `v0.90.4`, `v0.91.0` exist (annotated); the skill has no tag step; 2.1.337 adds `claude plugin tag` (`{name}--v{version}`, "validating that plugin.json and any enclosing marketplace entry agree") | R5 gains the tag step; q3, q4 |
| 8 | drift | files: `httpsock.py`, `telemetry.py` "log the headers (d8)" | built by 24.2: `verbs_host.py:768-769` reads `x-rmx-mod-version`, `x-rmx-mod-provenance`; `telemetry.log_mod_verb` (`telemetry.py:426`) writes `mod_version`, `mod_provenance`; no test pins it (`rg mod_provenance tests/` empty) | files: no host change; AC-4 pins it ([[#red-list]] 19, a pin) |
| 9 | drift | d8: the generated client sends the headers | `client.ts:72` (`modgen.py:516`) sends `Content-Type` and `X-Rmx-Schema` only | R7: `CLIENT_TS` sends both; provenance source q5 |
| 10 | drift | d8: `rmx mod status` reads "the newest per session" | a store's rows are in its `.refmatrix/cli.log` (`_append_cli_row`, `telemetry.py:416`; `read_cli_log`, `:781`); the hub's go to the global store's (`HubHandler`, `verbs_host.py:800`: root `hub.global_store_root()`); an append failure is dropped (`telemetry.py:422`) | R3: both logs, 10 sessions, "none seen" never "no mod" |
| 11 | drift (architecture) | d9: `rmx_mod`, a verb with CLI twins | `VERB_SURFACES = ("model", "engine")` (`verbs.py:214`): a model verb is an MCP tool (`mcp.py:183`) and a mod tool `mcp__rmx__mod`, an engine verb a mod hook call, both served by the daemon's verb host; an operator command is `INTERNAL_CLI` (`("switch",)`, `verbs.py:4776`, L423) or, frozen, `LEGACY_UNPAIRED` (`install-hooks`, `:4867`) | d9: `rmx mod` CLI-only in `INTERNAL_CLI`, logic in `modctl.py` (q1) |
| 12 | drift | R3: `deploy_root()` | `upgrade.deploy_root()` (`upgrade.py:103`): `$RMX_DEPLOY_ROOT`, else `~/refmatrix`, only when it holds `pyproject.toml` | R3 names it; AC-2 controls `HOME` and `RMX_DEPLOY_ROOT`; `enable` also refuses a deploy tree with no `mod/.claude-plugin/plugin.json` |
| 13 | drift | R3: "`~/.claude/settings.json`" | the engine reads `$CLAUDE_CONFIG_DIR` when set (2.1.337, code-read); nothing in `src/` reads it | R3: `$CLAUDE_CONFIG_DIR/settings.json`, else the home path; AC-2 sets it |
| 14 | 2.1.337 (code-read) | R3: "add `<deploy_root()>/mod` (existing entries kept)" | the engine splits the value on `path.delimiter`, trims and `~`-expands each entry, skips one that is neither absolute nor `~`-led, and de-duplicates by resolved path | R3: `os.pathsep`, entries compared resolved, a second `enable` a no-op |
| 15 | drift | R3: back up to `settings.json.bak.<ts>` beside the file | `compose.Backup` (`compose.py:662`) is the one backup primitive, under `taxonomy.user_home()/backups/`, "outside every `.claude/`" (`compose.py:655`) | q2 |
| 16 | drift | R3: what writing user settings means here | `hooks.py:2389`: "we never silently edit ~/.claude/settings.json"; a live session also writes that file | R3: the one rmx writer of it; `--dry-run`; a re-read before the replace; mode and symlink kept |
| 17 | drift | R5: the skill's text | the skill is compiled into `.claude/rmx-instructions.json` (`instructions.COMPILED_REL`; its gates are `#checklist-release` and `#checklist-deploy`); limit 10,000 B (`test_instruction_units.py:953`); 6,523 B now | R5: regenerated in the same commit, under the limit |
| 18 | drift | files: `refmatrix.cli` | a package since 29.5 (`src/refmatrix/cli/`, ADR 0006, `tools/split_maps/cli.json`); the CLI tree in `docs/ARCHITECTURE.md` is rendered (`test_docs_generated.py:33`; bug-512); every path classified once (`test_verb_parity.py:933`), the internal seed pinned (`:686`, `:962`) | files; [[#red-list]] 14 |
| 19 | drift | AC-4: "a guard test over `mod/`" | the top level at HEAD: `.claude-plugin hooks src tests types`; `hooks.json` holds `modules` only; a plugin can also carry `.mcp.json` or classic `hooks` entries, which d2 excludes as surely as `rules/` | d10: an allowlist in `modgen --check` (q8); AC-4's planted cases |
| 20 | drift | R2: README's install section | `README.md:100` `## Install` is the pip and venv path; no plugin text | R2: a section after it |
| 21 | 2.1.337 | d14 (24.5), R2: the `userConfig` knobs | `pluginConfigs["rmx@inline"].options` is read from user, `--settings` or managed settings, never project settings ([[mod-probe-batch4-results#ac8]]); an installed copy's id differs | d11; R2, R3 |
| 22 | 2.1.337 (code-read) | d4 | the variable from the process env or the user settings' `env` only (a project's `env` is filtered for it); `CLAUDE_CODE_PLUGIN_DIR_WATCH` exists; "Unset CLAUDE_CODE_PLUGIN_DIRS … to run without those folders" is the engine's own recovery hint | d4: every session of this user, every project (q7); rows N3, N4 |
| 23 | 2.1.337 (code-read) | d5 | a left-out module logs "hooks module … not loaded: another plugin of that name loads first (a managed one, or an earlier source)"; nothing reaches the session | d5, R4: d8's provenance is the record of which copy served |
| 24 | re-probe row 22 | R4, AC-3 | to probe (the lead's; it installs from a scratch marketplace) | R4, AC-3: user, project and local scope; N5 for a `--plugin-dir` dev copy |
| 25 | re-probe row 26 | AC-1 | `claude plugin validate` / `test` as an `rmxtest*` user with no login: to probe; 24.5 ran `claude plugin test` outside the lane ([[impl-task-24.5-mod-core#open]] item 1) | AC-1 runs where 24.4 R7's gates run; no change |
| 26 | held | the rest | `plugin.json` `name: rmx` (`test_mod_gates.py:60`); `hooks.json` → `../src/index.ts`; the handshake compares `identity.verb_hashes` (`handshake.ts:97`) and the status shows `vX≠vY` from `MOD_VERSION` (`health.ts:41`); ADR 0007 `#dist-rules-stay` (`0007:557`); `scripts/check-generated.sh` runs `modgen --check`; `src/refmatrix/templates/` (R6); `version.ts`'s importers `status.ts:6`, `health.ts:20` | no change |

{#rev-table}

### What Claude Code 2.1.337 changes here {#rev-337}

- **Options come from settings, never a project's** (d11, row 21). The knobs are per user and
  per copy id, so the README says where each copy reads them, `rmx mod enable` writes none, and
  `status` shows the deploy copy's. A project cannot tune the mod. {#rev-337-options}
- **The load:** `--plugin-dir` and `CLAUDE_CODE_PLUGIN_DIRS` both load a folder as
  `rmx@inline` (batch 4 #ac8 for `--plugin-dir`; code-read for the variable, row N3). The
  variable is a path list read from the process env or the user settings only, so d4's write
  turns the mod on for every session this user starts, in every project (q7), and R3 must keep
  the list form (rows 14, 22). {#rev-337-load}
- **An installed copy against a dev copy** stays row 22 (the lead's). The engine's code says the
  first-loaded source wins and the loser's module is left out with a debug line only, so the
  session record (d8) is the user's way to see which copy served. A second case appears once d4
  is live: a dev copy given by `--plugin-dir` (or loaded by `claude plugin test` and `validate`,
  the 24.4 R7 gates run on this machine) beside the deploy copy the user settings load (N5).
  {#rev-337-dup}
- **Not changed by 2.1.337:** d6's handshake by hashes, the 30 s fetch abort and the socket
  checks (24.5's), `tool.check` and context (24.6's). {#rev-337-held}

### What the re-probe rows could change {#rev-reprobe}

- **Row 22** (an installed copy against a `CLAUDE_CODE_PLUGIN_DIRS` or `--plugin-dir` copy, by
  scope): the installed copy never wins → R4's refusal is not built and AC-3 keeps only the
  status listing; it can win in any scope → the refusal for that scope, as R4 says. {#rp-22}
- **Row 26** (`claude plugin validate` / `test` as an `rmxtest*` user with no login): a no keeps
  AC-1's validate run where 24.5's TS gates ran, outside the lane on a `git archive` of a
  committed sha. {#rp-26}
- **Row N3, proposed (the lead's; ARCH-DRIFT in plan-24 `#reprobe`):** `CLAUDE_CODE_PLUGIN_DIRS`
  in a user settings `env` block (a scratch `CLAUDE_CONFIG_DIR`, so this machine's settings are
  not touched) loads the mod interactively and under `-p`, its tools under `rmx@inline`; the
  same entry in a project's `.claude/settings.json` does not. A no for the user block moves d4
  to another carrier (a shell profile export), a question for the user. {#rp-n3}
- **Row N4, proposed (the lead's):** a change under the loaded folder (a fast-forward of the
  deploy tree) reloads the mod in a live interactive session, and when (at the turn's end, or
  never); whether `session.start` runs again; whether the next request carries the new
  `X-Rmx-Mod-Version`. It sets R5's deploy text; a no means "the next session". {#rp-n4}
- **Row N5, proposed (the lead's):** with the variable set for the user, a dev copy given by
  `--plugin-dir`, and the copy `claude plugin test` and `claude plugin validate` load: which
  `rmx` loads. If the deploy copy can win there, the 24.4 R7 gates on this machine test the
  wrong copy, and they must run with user settings out of reach (`--setting-sources`, or a
  scratch `CLAUDE_CONFIG_DIR`): a change to `test_mod_gates.py`'s `run_claude`. {#rp-n5}

### The user's answers (L500, 2026-12-06) {#rev-answers}

Q233, asked one by one: q1, q2, q5, q6 and q8 as recommended. Three answers differ, and they
govern the text where it says otherwise: {#rev-answers-lead}

- **q3: the marketplace entry carries `version`,** rendered by `modgen` from `pyproject.toml`
  with `plugin.json`'s and `mod/src/version.ts`; `modgen --check` holds all three equal, and
  R7's test covers the marketplace entry. {#rev-answers-q3}
- **q4: releases are tagged `rmx--v<version>` by `claude plugin tag`,** which checks that
  `plugin.json` and the marketplace entry agree; R5's tag step runs it. The existing `v0.90.4`
  and `v0.91.0` tags stay as they are; no new `v<version>` tag is made. {#rev-answers-q4}
- **q7: a per-project switch is probed (row N6, the lead's):** whether a project's
  `.claude/settings.json` `enabledPlugins["rmx@inline"]: false` keeps the mod out of that
  project's sessions while the user settings load it. A yes: the README documents the switch,
  `rmx mod status` shows a project that turns it off, and a RED row tests that status line. A
  no: no switch in 24.7, and the README says the mod is inert in a project with no store
  (24.5 R2). {#rev-answers-q7}

**The lead's probes, batch 6** ([[mod-probe-batch6-results#results]]), settle the re-probe
rows: **22** the inline copy wins in every scope, so R4's refusal is not built and AC-3 keeps
only the status listing ([[#rp-22]]); **N3** the user settings `env` block loads the mod and a
project's does not (d4 as written); **N4** a change under the folder reloads a live session by
the next turn (R5 says so); **N5** `--plugin-dir` beats the user-settings copy and `claude plugin
test` tests the copy it is given, so `run_claude` needs no change, while a process-env copy
loses to the user settings (the README's dev loop uses `--plugin-dir`); **N6** a project's
`enabledPlugins["rmx@inline"]: false` keeps the mod out, so q7's yes branch holds (the README,
the status line, a RED row). {#rev-batch6}

### Questions (one line each) {#rev-questions}

- **q1 (d9):** `rmx mod` as a CLI-only operator command in `INTERNAL_CLI`, logic in
  `modctl.py` (recommended: a verb is a model tool or a mod engine call run by the daemon, and
  this one writes the user's settings), or a verb with a new `operator` surface (a 24.2a and
  ADR 0008 change)? {#rq1}
- **q2 (R3):** the backup through `compose.Backup` to `<user home>/backups/settings/`
  (recommended: the one backup primitive, outside `~/.claude/`), or `settings.json.bak.<ts>`
  beside the file as first written? {#rq2}
- **q3 (d1, d6):** the marketplace entry carries no `version` (recommended: one version place;
  `claude plugin tag` checks agreement only for an entry that has one), or modgen renders it
  too? {#rq3}
- **q4 (d7):** keep the repo's `v<version>` tags (recommended: two releases already carry
  them), or `claude plugin tag`'s `rmx--v<version>`? {#rq4}
- **q5 (d8):** the provenance is this copy's plugin id, from the engine's `$.plugin` if the
  2.1.337 types give it, else the mod's own `tool.describe` `provider.plugin` (batch 4:
  `rmx@inline`), `unknown` until known (recommended), or drop the provenance header? {#rq5}
- **q6 (R4):** `enable`'s refusal reads the user settings and the current project's two
  settings files (recommended; another project's install shows in its sessions' provenance),
  or shells out to `claude plugin list --json`? {#rq6}
- **q7 (d4):** no per-project opt-out in 24.7 (recommended: a project without a store registers
  nothing, 24.5 R2), or probe a project's `enabledPlugins["rmx@inline"]: false` as the switch?
  {#rq7}
- **q8 (d10):** d2's tree rule enforced by `modgen --check` (recommended: the commit gate and
  `check-generated.sh` see it), or by a test-only guard as first written? {#rq8}

### The lead's rulings on RED's issues (2026-12-06) {#red-rulings}

red-247's notes (`task-24.7-red-notes.md` `#issues`, RED tests `3f7134b0`) raised twelve items;
the lead rules the ones that need it. GREEN builds to these where the spec was open. {#red-rulings-lead}

| # | issue | ruling |
|---|---|---|
| D1 | AC-1's `./nope` exit 1: on 2.1.337 `validate --json` exits 0 with `errors []` and `contents []` | RED's reading stands: the target is the marketplace, its manifest is clean, a `contents` file is under `mod/`; `--strict`'s two warnings (no marketplace description, no plugin author) are not required |
| D2 | where q3's marketplace entry renders | as pinned: render key `../.claude-plugin/marketplace.json` (keys stay relative to `mod/`), written and checked beside `--mod-dir`'s parent, in `plugin.json`'s JSON format |
| D3 | `status`'s JSON keys and "the current project" | as pinned; the current project is the cwd's: its `.claude/` and its store |
| D4 | q5's provenance source | as pinned: `tool.describe`'s `provider.plugin` for the mod's own tools (an `mcp:rmx` provider is never taken); `CallOpts.provenance` defaults to `unknown` |
| D5 | R3's re-read refusal and R7's missing-`pyproject.toml` failure have no test | accepted: each needs a seam or a patch of what it reads; ch-bsd's release pass reads both |
| D6 | `disable`'s refusals, `disable` with nothing to remove, `enable` with no settings file | ruled, and red-247 adds the tests: `disable` refuses as `enable` does (no deploy tree, no manifest, a file that is not a JSON object: exit 1, nothing written); nothing to remove (or no file) is exit 0, nothing written, no backup, a line saying so; `enable` with no file writes a new file holding only `{"env": {"CLAUDE_CODE_PLUGIN_DIRS": "<deploy_root>/mod"}}`, no backup, a line saying none existed |
| D7 | N6 for `settings.local.json` was not probed | probed 2026-12-06: yes ([[mod-probe-batch6-results#results]]); row 16b gains the `local` leg |

### The RED list {#red-list}

rel: depends-on -> [[task-24.5-mod-core#red-list]]

Each AC's tests, the file under `tests/` (pytest) or `mod/tests/` (TS, run by `claude plugin
test mod`), and the E line each fails with at `235132e3`. HEAD has no `.claude-plugin/` at the
root, no `rmx mod` command, a `render()` without `release` or the two version files, and a
client that sends neither header. The E lines are predicted; RED records the exact text. Row 19
passes at HEAD (24.2 built the host half): it is a pin with its planted case, not a RED test.
Row 15 is written only if row 22 shows an installed copy can win. The CLI tree in
`docs/ARCHITECTURE.md` (`test_docs_generated.py:33`) goes red only when GREEN adds the command,
and GREEN re-renders it. {#red-list-lead}

| # | AC | test | E line at HEAD (predicted) |
|---|---|---|---|
| 1 | AC-1 | `tests/test_mod_gates.py::test_the_marketplace_validates_and_names_rmx` (R1's form, `--json`; a copy whose entry names `./nope` exits 1) | `AssertionError: no .claude-plugin/marketplace.json at the repo root` |
| 2 | AC-1, d1 | `tests/test_mod_gates.py::test_the_marketplace_entry_is_rmx_from_mod_with_no_version` (name `tangentland`; one entry; its source holds a `plugin.json` named `rmx`) | `FileNotFoundError: … .claude-plugin/marketplace.json` |
| 3 | AC-1, R7 | `tests/test_modgen.py::test_render_holds_the_manifest_and_version_ts_at_the_release` (`version.ts` leads with the `pyproject.toml` header) | `KeyError: '.claude-plugin/plugin.json'` |
| 4 | AC-1, R7 | `tests/test_modgen.py::test_check_fails_naming_a_version_file_at_another_version[plugin.json, version.ts]` | `AssertionError: a plugin.json at 0.0.0 passed modgen --check (exit 0)` |
| 5 | AC-1, R7 | `tests/test_modgen.py::test_a_release_bump_changes_exactly_the_two_version_files` | `TypeError: render() got an unexpected keyword argument 'release'` |
| 6 | AC-2 | `tests/test_mod_operator.py::test_enable_adds_the_deploy_mod_to_the_user_env_and_keeps_other_keys` | `Error: No such command 'mod'.` (exit 2) |
| 7 | AC-2 | `tests/test_mod_operator.py::test_enable_appends_after_an_existing_entry_with_os_pathsep` | `Error: No such command 'mod'.` |
| 8 | AC-2 | `tests/test_mod_operator.py::test_enable_backs_up_first_and_prints_the_diff_and_dry_run_writes_nothing` | `Error: No such command 'mod'.` |
| 9 | AC-2 | `tests/test_mod_operator.py::test_a_second_enable_writes_nothing` | `Error: No such command 'mod'.` |
| 10 | AC-2 | `tests/test_mod_operator.py::test_disable_restores_the_previous_value[absent, other-entry, other-env-keys]` | `Error: No such command 'mod'.` |
| 11 | AC-2 | `tests/test_mod_operator.py::test_enable_under_the_dev_tree_interpreter_writes_the_deploy_tree` | `Error: No such command 'mod'.` |
| 12 | AC-2 | `tests/test_mod_operator.py::test_enable_refuses_and_writes_nothing[no-deploy-tree, no-mod-manifest, not-a-json-object]` | `Error: No such command 'mod'.` |
| 13 | AC-2, R3 | `tests/test_mod_operator.py::test_the_settings_file_follows_claude_config_dir` | `Error: No such command 'mod'.` |
| 14 | AC-2, d9 | `tests/test_verb_parity.py::test_internal_cli_is_exactly_the_seeded_set_and_quotes_the_decision` (RED adds `mod status`, `mod enable`, `mod disable` to `_INTERNAL_SEED`) | `AssertionError: [('mod', 'disable'), ('mod', 'enable'), ('mod', 'status')]` |
| 15 | AC-3 (row 22: an installed copy can win) | `tests/test_mod_operator.py::test_enable_refuses_while_a_marketplace_rmx_is_enabled[user, project, local]` | `Error: No such command 'mod'.` |
| 16 | AC-3, R3 | `tests/test_mod_operator.py::test_status_lists_an_enabled_marketplace_rmx[user, project]` | `Error: No such command 'mod'.` |
| 17 | AC-4, d10 | `tests/test_modgen.py::test_check_refuses_a_plugin_tree_beyond_the_hooks_module[rules, CLAUDE.md, skills, commands, agents, mcp-json, hooks-entry]` (the committed tree passes) | `AssertionError: a copy with mod/rules/x.md passed modgen --check (exit 0)` |
| 18 | AC-4, d8 | `mod/tests/client.test.ts` › every request carries `X-Rmx-Mod-Version` (`MOD_VERSION`) and `X-Rmx-Mod-Provenance`: sync, submit and poll | `expected header X-Rmx-Mod-Version, received undefined` |
| 19 | AC-4, d8 | `tests/test_verb_host_http.py::test_the_mod_headers_land_in_the_requests_cli_log_row` (a request without them reads `null`) | none: passes at HEAD (`verbs_host.py:768`); a pin with its planted case |
| 20 | AC-4, d8 | `mod/tests/handshake.test.ts` › the provenance header is the copy's plugin id once known, `unknown` before (q5) | `expected X-Rmx-Mod-Provenance 'rmx@inline', received undefined` |
| 21 | AC-4, R3 | `tests/test_mod_operator.py::test_status_json_reports_the_newest_version_and_provenance_per_session` (rows seeded in a throwaway store's `cli.log` and the fixture's global store's) | `Error: No such command 'mod'.` |
| 22 | AC-4, R3 | `tests/test_mod_operator.py::test_status_json_reports_the_env_the_deploy_version_and_the_options` | `Error: No such command 'mod'.` |
| 23 | AC-5 | `tests/test_instruction_units.py::test_the_release_skill_carries_the_mod_steps` (`#checklist-release`: `modgen --write`, the tag; `#checklist-deploy`: `rmx mod status`; under 10,000 B; marked `repo_guard`) | `AssertionError: #checklist-deploy does not name 'rmx mod status'` |

{#red-list-table}
