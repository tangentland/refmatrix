---
gmd: "0.1"
id: task-24.8-retire-mcp-and-retarget
title: "Task 24.8: rmx mcp leaves the Claude Code path (it stays for other MCP clients), .mcp.json goes, and each held hook-shaped item gets one row naming the mod surface it would use, as row 18's input"
tags: [task, plan-24, mcp, retire, retarget, plan-16, plan-19, plan-21, plan-10]
metadata:
  node_type: task
  status: drafting
  created: 2026-10-20
  updated: 2026-11-29
---

# Task 24.8: retire `rmx mcp` on the Claude Code path; one row per held item {#root}

> Plan: [[plan-24-mod-transport]]
> Status: Drafting until the user approves plan-24. Re-specified 2026-11-29 ([[#cut]]); the r4
> text is at master `0044a4e3`.
> Depends on: [[task-24.7-distribution]] (the deploy copy loads in every session),
> [[task-24.5-mod-core]], [[task-24.6-context-and-observation]].
> Critical path (L357): no.

rel: part-of -> [[plan-24-mod-transport]]
rel: depends-on -> [[task-24.7-distribution]]
rel: depends-on -> [[task-24.5-mod-core]]
rel: depends-on -> [[task-24.6-context-and-observation]]
rel: implements -> [[plan-24-mod-transport#phase-held]]
rel: derives-from -> [[plan-24-mod-transport#reprobe]]
rel: derives-from -> [[spec-alignment-2026-11-26-reports#rows-14-16]]
rel: related-to -> [[feedback_mcp_server_reload_and_orphans]]
rel: related-to -> [[plan-of-plans#post-mod]]

## Why {#why}

G4: tools in the engine, so no `rmx mcp` process per client, no `/mcp` reconnect after a
deploy, no orphans, and no long-lived process whose spawn-time environment names a dead
session. And D1 is superseded: nothing retargets inside plan-24, so what this task owes the
held items is the list row 18 reads when it decides them against the mod as built (L129).
{#why-lead}

## Decisions {#decisions}

| # | decision | reason |
|---|----------|--------|
| d1 | `rmx mcp` STAYS as a command and module; it is removed only from the Claude Code path | refmatrix is usable from any MCP client; `mcp.py` is a thin adapter over the same verbs, held by the parity gate |
| d2 | The retirement is GATED on evidence that mod tools serve every context MCP tools serve today | removing MCP before the mod is shown to would take tools away |
| d3 | The `claude/channel` bus bridge stays in `mcp.py` for MCP clients | it is a capability of the MCP transport |
| d4 | The pid-pointer ladder and `_LONG_LIVED` are KEPT | the shell fallback and non-Claude-Code clients still need them; G1 retires the ladder on the Claude Code path only |
| d5 | Tool names do not change (24.4 d4: `mcp__refmatrix__rmx_*`), so agent `tools:` lists, units, skills and memories that name them need no edit | an edit sweep is churn with risk and no gain |
| d6 | The held items get ROWS, not rewrites: each row names the item, its state and the mod surface it would use; row 18 decides and re-specifies just in time | L129, L165; [[plan-24-mod-transport#q-held]] |

## Requirements {#requirements}

1. **R1, the gate (d2).** Before any change, the summary cites rows 12, 17, 23 and 24 of
   [[plan-24-mod-transport#reprobe]] with their records under `eval/mod_probe/`: a subagent
   calls mod tools (headless: yes), the main loop is offered them without a search step,
   subagents are served in an interactive session, and teammates are served. A negative on
   any stops this task; the finding goes to the plan and the user decides. {#r1}
2. **R2, `.mcp.json`.** Remove the `refmatrix` server entry (the tracked file's only entry:
   delete the file). Until then the two coexist: the mod's `$.tool.register` throw is caught
   and its handlers pass on tools it did not register (24.5 d13). The summary records the
   first session where `rmx mod status` shows the tools served by the mod. {#r2}
3. **R3, docs.** `CLAUDE.md` `#mcp-servers` and `docs/INTEGRATION.md`: Claude Code uses the mod;
   `rmx mcp` is for other MCP clients, with its `.mcp.json` snippet under that heading.
   `docs/SYSTEM.md` and `docs/ARCHITECTURE.md` gain the two HTTP tiers and the mod, pointing at
   24.2's ADR. The memory `feedback_mcp_server_reload_and_orphans` is amended by the lead (a
   new memory with `rel: amends`). {#r3}
4. **R4, no Claude Code caller of `rmx mcp`.** A test walks `hooks.py`'s render, the templates
   under `src/refmatrix/templates/` and `install.sh` for a `.mcp.json` writer or a `rmx mcp`
   Claude Code instruction, and plants one to prove it fails. {#r4}
5. **R5, the held items: one row each (d6).** The table below is committed with this task,
   re-read against the mod as built (a row whose surface the build or a probe changed is
   corrected), and linked from [[plan-of-plans#post-mod]] as row 18's input. No held spec is
   rewritten here. {#r5}

   | held item | state at 2026-11-29 | the mod surface it would use |
   |---|---|---|
   | plan-16, the grep shim (16.1 to 16.6), with R185 / R186's enforcement | post-mod; learning is off | `tool.call` on Bash and Grep sees the argv and the output the agent SAW, so the learner needs no re-run on Claude Code and the rewrite guard retires there; the shim stays for other shells |
   | 19.2, 19.5, 19.6's frozen parts | post-mod | `session.measure` gives context tokens and window per turn (re-probe row 15): real headroom in place of `hook_budget`'s fixed table, the instruction ledger's `bytes` as an input. 19.6 R8a is 10.3's marker, shipped |
   | 19.0's remainder (bug-100, bug-103, bug-104) | post-mod | `origin` on every tool event from 24.6 R4; the mod's `agentId` is the envelope's `agent_id` (row 25) |
   | 21.2, 21.4 R1 to R3 | post-mod by L355 | none: pull quality, verbs only. 21.4 R4 is I1.h's |
   | 21.3, the indexed-symbol nudge | post-mod | `tool.describe` fires per tool at session start (row 16): the pointer on the Grep tool itself. A context line beside a result is unproven (row 7) |
   | 21.5 phase B; 21.7 | frozen until the charter decision | every tool observed, on every loop, through 24.6 R4's builder; the capped input fields and a result-mention leg are theirs to add |
   | plan-10's dedupe (10.2, 10.4, 10.5, 10.6) with 25.1b | post-mod | no new transport: what was delivered is the verbs' knowledge (24.6 d3), so the dedupe lands in `rmx_scan_prompt` for both transports. Each 25.1b hook feature becomes an event-map row or a generated entry, one by one |
   | 25.2 (thin-prompt gate), 25.3 | post-mod by L355 | none specific: `terms.prompt_gate` is Python that both transports reach through the scan and recall verbs |
   | compaction-as-handoff's mod forms | C1 shipped (0.85.0) on shell entries | `prompt.context` for the pointer and `session.compact` for the save and the marker ([[plan-24-mod-transport#q-handoff]]; row 19) |
   | I1.g's agent-start block over `agent.spawn`; I1.e's Stop check over `turn.complete` | shipped or in flight on shell entries | `agent.spawn` reaches foreground and background subagents (row 12) but cannot key the once-ledger before the agent exists; holding a stop is unprobed (row 18) |
   | the pane, the bus wake, A1 (c) | moved here by [[plan-24-mod-transport#q-g5]] | `ui.render`, `$.command.register` (a plugin's command FILE is namespaced, row 9; a registered command's name is unprobed), `$.prompt.submit`; `rmx_bus_wait` on the hub |
   | plugin-carried skills and commands; `$.agent.register` | [[plan-24-mod-transport#q-carrier]], [[plan-24-mod-transport#q-agents]] | plugin distribution; `skill.prompt` now fires for packaged skills and commands and can add live store facts (rows 8, 9) |
   | reasoning capture; the PRIMER as a cache-stable section; session-start recall in `prompt.context` | cut from 24.6 | `session.append` (observe only), `prompt.section`, `prompt.context`; none reaches a subagent except `prompt.context`, which reaches all of them |

6. **R6, the follow-up candidates.** The other facilities of
   [[exploration-claude-code-mod-transport#facilities]] (`prompt.mention`,
   `prompt.autocomplete`, `prompt.suggest`, `$.model.fork`, `$.model.complete`,
   `telemetry.log`, a hub job lane, secret scrubbing limited to Bash output) stay listed there
   and get one POP line at row 18. The `tool.check` port of the shell guards is dead: 24.6 R6
   replaced it. {#r6}

## Acceptance criteria {#acceptance}

1. **AC-1 (R1).** The summary cites the four rows, each positive, or the task is closed
   blocked with the user's decision recorded. {#ac-1}
2. **AC-2 (R2, R4).** `.mcp.json` is gone from the tree; R4's walk finds no Claude Code
   `rmx mcp` caller and fails on its planted one; the MCP test files still pass (the server
   works for other clients). {#ac-2}
3. **AC-3 (R3).** `./scripts/lint-gmd.sh` is clean; `docs/INTEGRATION.md` holds the MCP snippet
   only under its non-Claude-Code heading. {#ac-3}
4. **AC-4 (R5).** Every row of R5's table names a state and a surface that match the tree and
   the re-probe table at merge time, and [[plan-of-plans#post-mod]] links the table. {#ac-4}

## Tests and files {#files}

R4's walk extends the hook render tests. {#test-strategy}

| file | change |
|---|---|
| `.mcp.json` | deleted (R2) |
| `CLAUDE.md`, `docs/INTEGRATION.md`, `docs/SYSTEM.md`, `docs/ARCHITECTURE.md` | R3 |
| this spec's R5 table; `workflow/plan-of-plans.md` | R5, R6 |
| the hook render tests | R4 |

## Cut on 2026-11-29 {#cut}

| r4 item | why it left |
|---|---|
| rewriting eleven held specs onto the mod, "reviewed by ch-bsd like any spec" (R5, d6, R6, AC-4) | D1 is superseded; L129 puts the decision at row 18; L165 ends ch-bsd rounds on specs and writes specs just in time |
| the agent-start row | I1.g owns agent-start context (L226) |
| rows built on `refmatrix.injected` and on `session.compact` rewriting `instructions` | 24.6 keeps no delivered set; 10.3 and C1 built the compaction lever on shell entries |
| the sixteen-candidate table (R7) | six of its rows are now decisions or rows of R5; the rest stay in the exploration |
| `eval/mod_probe/interactive.json` as the gate's file | the gate reads the plan's re-probe rows |

New since r4: R5's rows for plan-10, 25.1b, 25.2 / 25.3, C1's mod forms and the instruction
chain's two mod forms (L38, G27 owed them). {#cut-new}
