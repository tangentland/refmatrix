---
gmd: "0.1"
id: task-24.8-retire-mcp-and-retarget
title: "Task 24.8: rmx mcp leaves the Claude Code path (it stays for other MCP clients), .mcp.json goes, every mcp__refmatrix__ tool name is swept to the mod's, and the held items are pointed at the mod work"
tags: [task, plan-24, mcp, retire, retarget, plan-16, plan-19, plan-21, plan-10]
metadata:
  node_type: task
  status: approved
  created: 2026-10-20
  updated: 2026-11-29
---

# Task 24.8: retire `rmx mcp` on the Claude Code path; sweep the tool names {#root}

> Plan: [[plan-24-mod-transport]]
> Status: Approved by the user 2026-11-30 (L365); open items below are build-time gates. The user's answers are applied (L361: Q131, Q133).
> Open: the form of the mod's tool names ([[plan-24-mod-transport#open]]), which fixes what R7
> sweeps to; re-probe rows 17, 23 and 24 (R1's gate). Re-specified 2026-11-29 ([[#cut]]); the
> r4 text is at master `0044a4e3`.
> Depends on: [[task-24.7-distribution]] (the deploy copy loads in every session),
> [[task-24.5-mod-core]], [[task-24.6-context-and-observation]].
> Critical path (L357): yes (R7 edits the hook generator's capture matcher).

rel: part-of -> [[plan-24-mod-transport]]
rel: depends-on -> [[task-24.7-distribution]]
rel: depends-on -> [[task-24.5-mod-core]]
rel: depends-on -> [[task-24.6-context-and-observation]]
rel: implements -> [[plan-24-mod-transport#phase-held]]
rel: derives-from -> [[plan-24-mod-transport#reprobe]]
rel: derives-from -> [[spec-alignment-2026-11-26-reports#rows-14-16]]
rel: related-to -> [[feedback_mcp_server_reload_and_orphans]]
rel: related-to -> [[plan-24-mod-transport#mod-work]]

## Why {#why}

G4: tools in the engine, so no `rmx mcp` process per client, no `/mcp` reconnect after a
deploy, no orphans, and no long-lived process whose spawn-time environment names a dead
session. The plugin is named `rmx`, so the mod's tools are not the MCP server's under another
transport: their names change, once, and this task makes the change everywhere (plan D9). The
held items are not this task's: they left plan-24 for the mod work (L361, Q131). {#why-lead}

## Decisions {#decisions}

| # | decision | reason |
|---|----------|--------|
| d1 | `rmx mcp` STAYS as a command and module; it is removed only from the Claude Code path | refmatrix is usable from any MCP client; `mcp.py` is a thin adapter over the same verbs, held by the parity gate |
| d2 | The retirement is GATED on evidence that mod tools serve every context MCP tools serve today | removing MCP before the mod is shown to would take tools away |
| d3 | The `claude/channel` bus bridge stays in `mcp.py` for MCP clients | it is a capability of the MCP transport |
| d4 | The pid-pointer ladder and `_LONG_LIVED` are KEPT | the shell fallback and non-Claude-Code clients still need them; G1 retires the ladder on the Claude Code path only |
| d5 | Tool names CHANGE: `mcp__refmatrix__rmx_<verb>` becomes the mod's name (24.4 d4), and nothing keeps the old one alive on Claude Code. This task sweeps every place that names a tool (R7) in the commit that removes the server | the user, L361: the plugin is `rmx` (Q133), and the move is one-way, so breaking changes are expected (Q136; plan D9). r4's d5 kept the names to spare the sweep |
| d6 | The held items get a pointer, not rows and not rewrites | the user, L361 (Q131): they move into the mod work and are specified with it |

## Requirements {#requirements}

1. **R1, the gate (d2).** Before any change, the summary cites rows 12, 17, 23 and 24 of
   [[plan-24-mod-transport#reprobe]] with their records under `eval/mod_probe/`: a subagent
   calls mod tools (headless: yes), the main loop is offered them without a search step,
   subagents are served in an interactive session, and teammates are served. A negative on
   any stops this task; the finding goes to the plan and the user decides. {#r1}
2. **R2, `.mcp.json`.** Remove the `refmatrix` server entry (the tracked file's only entry:
   delete the file). Until then the two coexist under different names, and a session lists
   both tool sets (24.5 d13). A consumer project's own `refmatrix` server entry goes at that
   project's install window, together with its agents' lists (R7). The summary records the
   first session where `rmx mod status` shows the tools served by the mod. {#r2}
3. **R3, docs.** `CLAUDE.md` `#mcp-servers` and `docs/INTEGRATION.md`: Claude Code uses the mod;
   `rmx mcp` is for other MCP clients, with its `.mcp.json` snippet under that heading.
   `docs/SYSTEM.md` and `docs/ARCHITECTURE.md` gain the two HTTP tiers and the mod, pointing at
   24.2's ADR. The memory `feedback_mcp_server_reload_and_orphans` is amended by the lead (a
   new memory with `rel: amends`). {#r3}
4. **R4, no Claude Code caller of `rmx mcp`.** A test walks `hooks.py`'s render, the templates
   under `src/refmatrix/templates/` and `install.sh` for a `.mcp.json` writer or a `rmx mcp`
   Claude Code instruction, and plants one to prove it fails. {#r4}
5. **R5, the held items: a pointer (d6).** They are the mod work's:
   [[plan-24-mod-transport#mod-work]]. Nothing here specifies or rewrites one. {#r5}
6. **R6, the other facilities.** The follow-up facilities of
   [[exploration-claude-code-mod-transport#facilities]] stay listed there for the mod work.
   The `tool.check` port of the shell guards is dead: 24.6 R6 replaced it. {#r6}
7. **R7, the tool-name sweep (d5).** In the commit that removes `.mcp.json`: every
   `mcp__refmatrix__rmx_<verb>` becomes the mod's name in the agents' `tools:` lists
   (`src/refmatrix/templates/agents/`, and each project's copies at its next
   `rmx install-hooks --apply`), in units' binds and reasons, in skills and commands, in
   `hooks.FOCUS_CAPTURE_MATCHER`, and in `CLAUDE.md`, `PROJECT_PROFILE.md` and
   `docs/INTEGRATION.md`. A guard test finds no `mcp__refmatrix__` in the templates, the
   units or the hook render, and fails on a planted one. An agent's list and the server it
   names change together: a list naming a tool that no longer exists loses it silently.
   Memories that name the tools are the lead's to amend. {#r7}

## Acceptance criteria {#acceptance}

1. **AC-1 (R1).** The summary cites the four rows, each positive, or the task is closed
   blocked with the user's decision recorded. {#ac-1}
2. **AC-2 (R2, R4).** `.mcp.json` is gone from the tree; R4's walk finds no Claude Code
   `rmx mcp` caller and fails on its planted one; the MCP test files still pass (the server
   works for other clients). {#ac-2}
3. **AC-3 (R3).** `./scripts/lint-gmd.sh` is clean; `docs/INTEGRATION.md` holds the MCP snippet
   only under its non-Claude-Code heading. {#ac-3}
4. **AC-4 (R7).** After the sweep no template, unit or generated hook entry names
   `mcp__refmatrix__`; the guard fails on its planted case; a packaged agent spawned in a
   scratch project with the mod live is offered the tools its `tools:` list names (the
   headless method of [[plan-24-mod-transport#reprobe]] row 12); `rmx install-hooks --check`
   is clean after `--apply`. {#ac-4}

## Tests and files {#files}

R4's walk and R7's guard extend the hook render tests. {#test-strategy}

| file | change |
|---|---|
| `.mcp.json` | deleted (R2) |
| `CLAUDE.md`, `docs/INTEGRATION.md`, `docs/SYSTEM.md`, `docs/ARCHITECTURE.md` | R3 |
| `src/refmatrix/templates/` (agents, units, skills, commands), `src/refmatrix/hooks.py`, `.claude/PROJECT_PROFILE.md` | R7 |
| the hook render tests | R4, R7 |

## Cut on 2026-11-29 {#cut}

| r4 item | why it left |
|---|---|
| rewriting eleven held specs onto the mod, "reviewed by ch-bsd like any spec" (R5, d6, R6, AC-4) | D1 is superseded and the held items left plan-24 for the mod work (L361, Q131); the rows this revision first wrote are at master `403d28a9` |
| "tool names do not change" (d5) | the plugin is `rmx`; breaking changes are expected (plan D9) |
| the sixteen-candidate table (R7) | its rows are decisions now, or the mod work's; the rest stay in the exploration |
| `eval/mod_probe/interactive.json` as the gate's file | the gate reads the plan's re-probe rows |

New since r4: R7, the sweep. {#cut-new}
