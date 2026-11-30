---
gmd: "0.1"
id: task-24.7-distribution
title: "Task 24.7: distribution — a marketplace file in the public repo, the deploy tree's mod loaded through CLAUDE_CODE_PLUGIN_DIRS, the plugin `rmx` carrying the hooks module only and never a rule or a CLAUDE.md, the first of two same-named copies loading, and the deploy steps rewritten in the release skill"
tags: [task, plan-24, mod, distribution, marketplace, deploy, release]
metadata:
  node_type: task
  status: approved
  created: 2026-10-20
  updated: 2026-11-29
---

# Task 24.7: distribution {#root}

> Plan: [[plan-24-mod-transport]]
> Status: Approved by the user 2026-11-30 (L365); open items below are build-time gates. The user's answers are applied (L361: Q133, Q134).
> Open: re-probe row 22 (an installed copy against a `--plugin-dir` copy). Re-specified
> 2026-11-29 ([[#cut]]); the r3 text is at master `0044a4e3`.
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
| d1 | The plugin is named `rmx`. `.claude-plugin/marketplace.json` at the REPO ROOT holds one entry `{ "name": "rmx", "source": "./mod" }`, marketplace name `tangentland`; the install line is `/plugin install rmx --marketplace tangentland/refmatrix` | the user, L361 (Q133): "the namespace should be rmx: not refmatrix"; the mod stays in `mod/` beside the Python it is generated from |
| d2 | **The plugin carries the hooks module and the tools it registers, and nothing else: never rules or a `CLAUDE.md`, and in plan-24 no skill, command or agent.** Commands stay installer-generated under their bare names. Skills may move into the plugin in the mod work: a plugin skill takes a local overlay through `skill.prompt`, also when an agent preloads it ([[plan-24-mod-transport#reprobe]] rows 27, 28) | the user, L361 (Q133): "1 makes sense, but if the skills have local override capability like our current agent definitions I could see adding them to the plugin"; plan D8, D10 |
| d3 | **Agents: H1.c's installed files stay until the switch; the target is mod-registered agents** (core + the project's `.local.md` overlay, `skills:` rebuilt from the current stacks and practices at `session.start`), named `rmx:<role>` without the `ch-` prefix. Probes 1 to 3 read yes headless (rows 29 to 31). The registration and the rename are the mod work's and are specified there ([[plan-24-mod-transport#agents]]); this task builds neither | the user, L361 (Q134); plan D11 |
| d4 | The workstation loads the deploy copy through `CLAUDE_CODE_PLUGIN_DIRS=~/refmatrix/mod` in `~/.claude/settings.json`'s `env` block, written by a verb, backed up and diffed, on the user's go | that variable is read from the process env or the USER settings' env, loaded as `--plugin-dir` is, and watched in an interactive session |
| d5 | Double load: the engine loads only the first plugin of a name (batch 2 #p6). Which wins between an INSTALLED copy and a `--plugin-dir` copy is row 22 of the re-probe. If the installed copy can win, `rmx mod enable` refuses while a marketplace install of `rmx` is enabled and names the command that disables it | D5 says the deploy copy wins; the engine decides load order, so the guard is in the operator verb |
| d6 | `mod/.claude-plugin/plugin.json` `version` is the rmx version, written by `modgen`. The handshake compares verb-schema hashes (24.5 d3), not versions. Packaged instruction files keep their own versions (L241); the plugin holds none of them under d2 | the mod is code released with rmx, not a packaged instruction |
| d7 | A release is a commit on `master` with the bumped version, tagged `v<version>`; the user pushes `main` and the tag | the user pushes (CLAUDE.md); a marketplace install reads the default branch |
| d8 | Each mod request carries `X-Rmx-Mod-Version` and `X-Rmx-Mod-Provenance`; the daemon logs them in 24.2 R9's row; `rmx mod status` reads the newest per session | the CLI cannot read the engine; the rows are the durable place that says which mod build serves a session |
| d9 | The operator surface is a verb, `rmx_mod(action: status \| enable \| disable)`, with CLI twins | every capability is a verb first |

## Requirements {#requirements}

1. **R1, the marketplace file (d1).** `claude plugin validate .` at the repo root reads it, the
   manifest and the hooks module in one run, exit 0. {#r1}
2. **R2, the install path.** README's install section gains d1's line and states that the mod
   needs a local `rmx` (it spawns the project's `rmx` when the daemon is absent, D4), a running
   hub for global memory, and `rmx install-hooks --apply` in each project as before: the
   plugin installs no rule, skill, command or agent (d2). {#r2}
3. **R3, `rmx_mod` (d4, d9).** `status`: the env block's `CLAUDE_CODE_PLUGIN_DIRS`, whether it
   names `<deploy_root()>/mod`, that tree's `plugin.json` version, and per recent session the
   newest mod version and provenance seen (d8). `enable`: back up `~/.claude/settings.json` to
   `settings.json.bak.<ts>`, add `<deploy_root()>/mod` (existing entries kept), write
   atomically, print the diff. `disable`: the inverse. The only path it ever writes is
   `<deploy_root()>/mod`, never the tree the command runs from; no deploy tree → it refuses
   with the reason. {#r3}
4. **R4, first wins (d5).** README and the release skill state that two plugins named
   `rmx` never both load. Probe row 22 is recorded before this task merges, and
   `rmx_mod` implements d5's refusal only if the installed copy can win. {#r4}
5. **R5, the deploy steps live in one place.** The `release-deploy` skill (I1.d) and
   `workflow/ORCHESTRATION.md` `#release` step 3 gain: the mod reloads itself when the fast-
   forward changes the watched folder (a session mid-turn reloads when the turn ends), and
   `rmx mod status` shows the new version on the next request. `CLAUDE.md` and the profile are
   not edited for it. {#r5}
6. **R6, what the mod work adds here (not built in plan-24).** When skills or agents move to
   the plugin (d2, d3), `rmx install-hooks` stands down for exactly the components the plugin
   carries and `--check` reports them as `carried by the plugin`, never as missing; a
   plugin-carried skill is a generated copy of `src/refmatrix/templates/`, under `--check`;
   and `--check` reports an installed rule whose pack version differs from the live plugin's
   ([[refmatrix/adr-0007-instruction-architecture#dist-rules-stay]]). Specified with the mod
   work ([[plan-24-mod-transport#mod-work]]). {#r6}

## Acceptance criteria {#acceptance}

1. **AC-1 (R1, d6).** `claude plugin validate .` exits 0, run where 24.4 R7 runs its
   gates; a `plugin.json` edited to another version fails `modgen --check`. {#ac-1}
2. **AC-2 (R3).** Against a fixture `HOME` (`mkdtemp`): `rmx mod enable` writes the variable,
   keeps an existing entry, leaves a `.bak` and prints the diff; `disable` restores the
   previous value; run from a dev-tree interpreter it still writes `<deploy_root()>/mod`; with
   no deploy tree it refuses. No test reads or writes the real user settings. {#ac-2}
3. **AC-3 (R4).** Probe row 22 holds a result for user scope and project scope; if the
   installed copy can win, `rmx mod enable` against fixture settings with
   `rmx@tangentland` enabled refuses and names the disabling command. {#ac-3}
4. **AC-4 (d2, d8).** The plugin tree holds no `rules/`, `CLAUDE.md`, `skills/`, `commands/` or
   `agents/` (a guard test over `mod/`, with a planted `mod/rules/x.md` failing it); a request
   with the two headers leaves them in its row and `rmx mod status --json` reports them. {#ac-4}
5. **AC-5 (R5).** `./scripts/lint-gmd.sh` is clean; the release skill names `rmx mod status`.
   {#ac-5}

## Tests and files {#files}

A new behaviour file for the operator verb under a fixture `HOME`; the gates extend 24.4's.
The first `rmx mod enable` on this workstation changes the user's Claude Code settings: it is
the lead's step, announced, at the user's window. {#test-strategy}

| file | change |
|---|---|
| `.claude-plugin/marketplace.json` | new (R1) |
| `mod/.claude-plugin/plugin.json`, `src/refmatrix/modgen.py` | the version (d6); the two headers in the generated client (d8) |
| `src/refmatrix/verbs.py`, `refmatrix.cli` | `rmx_mod` and its twins (R3) |
| `src/refmatrix/httpsock.py`, `src/refmatrix/telemetry.py` | log the headers (d8) |
| `README.md`, the `release-deploy` skill, `workflow/ORCHESTRATION.md` | R2, R4, R5 |

## Cut on 2026-11-29 {#cut}

| r3 item | why it left |
|---|---|
| "one version for rmx and the mod" as the handshake (d5) | per-file versions (L241); the handshake is the schema hash |
| the deploy section in `CLAUDE.md` and `PROJECT_PROFILE.md` (R6) | the release skill replaced that text (I1.d); I1.h shrinks both files |
| the `claude -p` and desktop-host paragraph (R7) | the facts are rows 14 and 20 of the re-probe; the README says what they read at build time |
| pinning the marketplace entry to a tag (d7) | an unconfirmed field; the default-branch rule stands |

New since r3: d1's name, d2, d3, R6 and AC-4's guard, from ADR 0007 and the user's answers
(L361). {#cut-new}
