---
gmd: "0.1"
id: plan-24-mod-transport
title: "Plan 24: refmatrix's Claude Code integration as a mod — tighter integration (real session identity, in-engine context injection, tool-call observation, in-engine tools, live surfaces), with hooks kept as the fallback"
tags: [plan, mod, plugin, hooks, mcp, transport, http, integration]
metadata:
  node_type: plan
  status: in-progress
  created: 2026-10-20
  updated: 2026-11-29
---

# Plan 24: mod transport {#root}

**Date:** 2026-10-20; revised 2026-11-29 ([[#revision]]) and amended the same day to the user's
answers ([[#questions]], L361).
**Status:** Approved by the user 2026-11-30 (L365), with the ten task specs. The user's answers
are applied (L361, Q131 to Q139; L364, Q140: tools are `mcp__rmx__<verb>`). What is still open is
the `to probe` rows of [[#reprobe]], each a gate inside the task that needs it, and 24.2's ADR,
written as 24.2's first step; [[#tasks]] lists them per spec. The
transition was DECIDED on 2026-10-20.
**Origin:** [[exploration-claude-code-mod-transport]]; the wave change is
[[plan-review-2026-10-14#t13-mod-gate]].

rel: derives-from -> [[exploration-claude-code-mod-transport]]
rel: implements -> [[exploration-claude-code-mod-transport#reason]]
rel: amends -> [[plan-review-2026-10-14#t13-mod-gate]]
rel: depends-on -> [[task-3.7-verb-it-backlog]]
rel: depends-on -> [[refmatrix/adr-0007-instruction-architecture#split]]
rel: depends-on -> [[refmatrix/adr-0006-module-layout-and-layering]]
rel: derives-from -> [[spec-alignment-2026-11-26#rows-14-16]]
rel: derives-from -> [[design-note-tool-keyed-context-2026-11-15]]
rel: related-to -> [[plan-16-invisible-grep-shim]]
rel: related-to -> [[plan-21-agent-context-usage]]
rel: related-to -> [[plan-19-adaptive-memory-budget]]

## Why: tighter integration {#why}

The user, 2026-10-20: "the spawn cost is not the primary reason to make the transition. The main
reason is tighter integration." refmatrix reaches Claude Code from OUTSIDE the engine today:
generated shell hooks that see a stdin envelope and print text, an MCP stdio server, and a
session identity reconstructed from pids and pointer files. Inside the engine, refmatrix sees
what Claude Code sees and acts where it acts. {#why-lead}

### Integration goals {#goals}

- **G1 Real session identity.** Every event carries the session; the pointer / pid resolver
  ladder (bug-109, 21.1's resolver, bug-139's wrong ring) retires on the Claude Code path.
- **G2 Context where the model reads it.** `prompt.submit` carries the per-prompt context beside
  the prompt, outside the transcript. Sizes stay those of `hook_budget.CHANNEL_BUDGET_BYTES`
  on both transports: one budget table, so the mod cannot become the larger channel by
  accident. The PRIMER stays `CLAUDE.md`'s import at its size (L224); a cache-stable section
  is a later candidate ([[refmatrix/adr-0007-instruction-architecture#primer]]), not this
  plan's.
- **G3 Tool calls observed, not intercepted by shell.** `tool.call` sees every call AND its
  result (`await next(e)`): STM refs from real results instead of a re-parsed stdin envelope,
  for every tool and every loop.
- **G4 Tools in the engine.** `$.tool.register`, generated from `VERBS`; no `rmx mcp` process,
  no reconnect after a deploy, no orphans ([[feedback_mcp_server_reload_and_orphans]]).
- **G5 Live surfaces.** Status line (store / hub health, version skew, focus subject, queue
  depth) and toasts (fast-exit, crash loop, version mismatch). The pane and the bus wake are
  the mod work's ([[#mod-work]]).
- **G6 Failures visible.** A failing hook is a transcript line and a debug-log line, never a
  `2>/dev/null || true`.

Spawn cost is a secondary benefit, measured as a before/after baseline (24.0), not a gate.
{#goals-tail}

## Decisions {#decisions}

D0 to D6 are the user's of 2026-10-20. D1 is superseded. D7 and D8 come from ADR 0007
(Accepted, L226). D9 to D12 are the user's of 2026-11-29 (L361). {#decisions-lead}

| # | decision | where |
|---|----------|-------|
| D0 | The transition is made for tighter integration; spawn cost is secondary and does not gate it | [[exploration-claude-code-mod-transport#reason]] |
| D1 | **Superseded by the user, 2026-11-13 (D-Q5).** It read: the hook-shaped work (plan-16's build, 19.5 R1, 19.6's injection design, 21.2-21.4) retargets to the mod instead of being built on hooks. What happened instead is [[#d1-superseded]] | [[plan-review-2026-10-14#t13-mod-gate]]; [[ledger-decisions#decisions]] row `plan-24 · D1` |
| D2 | Two HTTP tiers: per-store (each daemon) and hub (global, federated, discovery) | [[exploration-claude-code-mod-transport#http-tiers]] |
| D3 | The per-store surface serves VERBS ONLY, run server-side; raw ops stay on `rmxd.sock` | [[exploration-claude-code-mod-transport#http-verbs-only]] |
| D4 | No daemon ⇒ the mod spawns the PROJECT's `rmx` (never PATH's); busy never spawns | [[exploration-claude-code-mod-transport#verb-host-absent]] |
| D5 | Distribution: marketplace AND deploy-tree `--plugin-dir`; version + schema handshake; the deploy copy wins | [[exploration-claude-code-mod-transport#distribution]] |
| D6 | Measurements run on refmatrix alone (the only active project) | [[exploration-claude-code-mod-transport#gate-instrument]] |
| D7 | The mod is a second TRANSPORT for the units, verbs and budgets that exist, never a second design: `tool.check` reads the compiled table through the dispatcher's own `decide`; agent-start context is I1.g's block; the once-ledger is `.emitted/` | [[refmatrix/adr-0007-instruction-architecture#split]] |
| D8 | The plugin never carries path-scoped rules or a `CLAUDE.md`; `rmx install-hooks` stays the installer of those, of the units and of every per-project file, under `--check` | [[refmatrix/adr-0007-instruction-architecture#dist-rules-stay]] |
| D9 | **The move to the mod is one-way, so API and DDL breaking changes are expected** (the user: "the transition to the mod/plugin i woul consider a one-way trip. So api/ddl breaking changes are expected"). A spec does not keep an old name, shape or schema to spare a migration; what is kept is kept for a caller that still exists, and says which | L361 (Q136); [[#breaks]] |
| D10 | The plugin is named `rmx` (namespace `rmx:`, never `refmatrix:`) and carries the hooks module and its tools only. Skills may move into the plugin, in the mod work, because a plugin skill takes a local overlay ([[#reprobe]] rows 27, 28) | L361 (Q133); [[task-24.7-distribution#decisions]] |
| D11 | **Agents: the target is mod-registered agents.** At `session.start` the mod registers each agent from its core and the project's `.local.md` overlay, with `skills:` rebuilt from the project's current stacks and practices. The switch is made once probes 2 and 3 pass ([[#reprobe]] rows 30, 31: yes, headless; row 32 is read before the switch); until then H1.c's installed files stay. Agent names change either way: `rmx:<role>` without the `ch-` prefix if registration is namespaced, else `rmx-<role>` | L361 (Q134); [[#agents]] |
| D12 | The STM ring records an Agent, SendMessage or MCP call by tool name only. The mod also writes the call's full prompt or message, capped, to a session log indexed by `tool_use_id`, the key the ring row carries: read on demand, never injected, never used for topics or digests | L361 (Q138); [[task-24.6-context-and-observation#r9]] |

**D1 superseded: where the held items went.** Verb-side logic was built on the hook transport
(D-Q5): 25.1 shipped; compaction-as-handoff shipped as C1 (0.85.0); 10.3's marker and the
tool-keyed rules are merged as I1.b to I1.e (in 0.89.0, installed at window 1); agent-start
context is I1.g (queue item 3). **The eleven held items leave plan-24 (L361, Q131):** each
moves into the mod work that uses the transport and is specified with it, and the mod work is
fully specified before any of it is implemented. Plan-24 re-specifies none of them, and 24.8
keeps a pointer ([[#mod-work]]). {#d1-superseded}

**The mod work** is what is built on this transport once plan-24 has built it (row 7 of
[[plan-of-plans#queue]]): the held items and the rest of [[plan-of-plans#post-mod]]. It is specified in full before any of it is
implemented (L361). This revision sends it, by the user's answers: the held hook-shaped specs
(plan-16; 19.5 and 19.6's frozen parts; 21.2 to 21.4; plan-10's dedupe with 25.1b; 25.2 and
25.3); the pane, `rmx_bus_wait` and the wake, with A1 (c) (Q137); mod-registered agents and
the agent rename ([[#agents]]); plugin-carried skills (D10); and the mod forms that plan-24
leaves on shell entries or cut from 24.6 ([[task-24.6-context-and-observation#cut]]).
{#mod-work}

**Agents (D11): what is shown, and what the rename touches.** `$.agent.register` exists and
names the agent `<plugin>:<name>`, so the names are `rmx:<role>` (`rmx:architect`, `rmx:bsd`,
`rmx:gmd-curator`). A registered agent's `skills:` may name a bare installer skill and its
body is preloaded; a prompt the mod composes from a core and a project overlay file reaches
the agent ([[#reprobe]] rows 29 to 31, headless, foreground). Registering is therefore also
the rename, and both land in the mod work, specified there: until then nothing in plan-24
registers or renames an agent, and 24.5's agent map and every `who: agent:<type>` binding
accept both names ([[refmatrix/adr-0007-instruction-architecture#dist-agent-lists]]). The
rename touches: the agent files under `src/refmatrix/templates/agents/` and each project's
installed copies and roster; `subagent_type` in commands, skills, briefs
(`workflow/agents/`) and `workflow/ORCHESTRATION.md`; `who: agent:` binds in units; the
overlays (`.claude/agents/<name>.local.md`) and their `<role>-local` skills; the agent list
in `CLAUDE.md`; and `agent_type` in ledger rows, where the switch is a regime mark. The set
of agents registered is the one L362 fixes: a definition for every role rmx dispatches (a
builder, a runner and a prober are added in the mod work) and no `general-purpose` agent.
{#agents}

**What D9 changes in these specs, and what is still kept.** Changed: 24.2 builds the catalog
key table (Q136); the mod's tools are `mcp__rmx__…`, not `mcp__refmatrix__…`, and 24.8 sweeps
the old name instead of preserving it ([[#open]]); the `$.state` keys are `rmx.*`; agents are
renamed (D11). Kept, each for a caller that still exists: the line-JSON protocols of
`rmxd.sock` and `hub.sock` beside the new HTTP sockets (every deployed `rmx` speaks them
during an upgrade: 24.2 R1, 24.3 d3); `rmx mcp`, the `claude/channel` bridge and the
pid-pointer ladder (other MCP clients and the shell entries: 24.8 d1, d3, d4); the generated
hook commands' output and exit codes (the shell entries that are not moved, and the fallback:
24.2a R10); `recall_channel`'s inference when no `trigger` is passed (CLI callers outside the
hooks: 24.2a R9); the CLI's documented fall-back to the global store when no project store is
found (24.3 R3). {#breaks}

## Tasks {#tasks}

Every spec is `approved` (L365). "Open" is what is not yet settled in it: a `to probe` row of
[[#reprobe]] the spec waits on, a gate inside its build.
{#tasks-lead}

| task | what | goal | open |
|------|------|------|--------|
| [[task-24.0-hook-cost-baseline]] | the cost of each generated hook command, before and after the mod, timed around the process by I1.b0's harness; a baseline, not a gate | secondary | nothing |
| [[task-24.1-store-runtime-identity]] | the store records what it runs (rmx binary, version, verb-schema hash per verb, sockets) in `.refmatrix/identity.json` on daemon start | G4, D4, D5 | nothing |
| [[task-24.2a-hook-verbs-explicit-session]] | the hook paths the mod takes over become verbs; every session-dependent verb takes an explicit `session`; a caller context replaces the pid ladder in-host | G1, G3 | nothing |
| [[task-24.2-daemon-verb-host-http]] | in-daemon verb host + the per-store HTTP socket (`rmxd-http.sock`), verbs only (D3); the catalog key table | G4 | its ADR is unwritten; row 21 |
| [[task-24.3-hub-http-discovery]] | hub HTTP on `hub-http.sock`: discovery (cwd → store socket + identity), global memory, federated verbs (D2) | G4 | nothing |
| [[task-24.4-generated-mod-surface]] | verb-schema export; the mod's tools and routes GENERATED from `VERBS`; the instruction prefilter generated for TS; a transport-error classifier twin with cross-language parity | G4 | the tool-name form ([[#open]]); rows 21, 26 |
| [[task-24.5-mod-core]] | the mod: `session.start` handshake, real session identity end to end, tool registration, status line + toasts, outbox, `userConfig` | G1, G4, G5, G6 | rows 17, 21, 23, 24 |
| [[task-24.6-context-and-observation]] | context and observation move in: `prompt.submit`, `tool.call`, `turn.complete`; `tool.check` as a transport of the compiled table; the tool-event builder and the call log; shell entries stand down per class while the mod is live | G1, G2, G3, G6 | rows 5, 6, 7, 19, 20, 24; the call log's cap (65,536 B) and action name are the spec's choices |
| [[task-24.7-distribution]] | distribution: marketplace file, deploy `CLAUDE_CODE_PLUGIN_DIRS`, the plugin `rmx` carrying the hooks module only, the double-load rule (D5) | — | row 22 |
| [[task-24.8-retire-mcp-and-retarget]] | retire `rmx mcp` on the Claude Code path; the tool-name sweep; a pointer to the mod work | G4 | the tool-name form ([[#open]]); rows 17, 23, 24 |

## Phasing {#phasing}

- **Mod start (queue row 17): 24.0 ∥ 24.1,** when the user approves this plan. 24.0's first
  run is taken after window 2 (I1.g installed), so the hook set it times is the one the mod
  replaces. Nothing waits on a week of data. {#phase-now}
- **24.2a → 24.2 → 24.3 → 24.4 → 24.5 → 24.6 → 24.7 → 24.8** follow. Task 3.7, the one
  dependency on built work, is met (`91ddbe0`, 0.81.0). Each spec names modules and symbols,
  not lines: `cli.py` is the package `refmatrix/cli/` after the lean 29.5 (L355 (b)), which
  merges before 24.2a edits it. {#phase-build}
- **The held items** have left this plan for the mod work ([[#d1-superseded]], [[#mod-work]]).
  {#phase-held}

**Process (L355 (c), L356, L357).** One agent writes a task's tests and its change, each test
seen failing first; the lead reads the diff; the task's tests and every importer's pass in a
lane slot. A critical-path task gets its one ch-bsd pass before it merges: 24.2a, 24.2, 24.3,
24.5, 24.6, 24.7 and 24.8 (it edits the hook generator's matcher) are critical-path; 24.0 (no
`src/`), 24.1 and 24.4 are not. Tests are
named for the behaviour, in the feature's file (CLAUDE.md `#test-discipline`); no spec here
names a `test_task24_*` file any more. Each spec is read once more against master when it is
next (L165), and an ADR for the two-tier verb host is authored by ch-architect before 24.2 is
built. {#process}

## The 2026-11-29 revision {#revision}

Queue item 5 (row 16, L355), on the inputs that exist: ADR 0007 and what shipped of it through
0.89.0, ADR 0006 and the lean 29.5, the stale-point list of
[[spec-alignment-2026-11-26-reports#rows-14-16]] (L297 (6)), the Claude Code facts of
[[reference_claude_code_mod_probe_facts]], and a re-probe on 2.1.332 ([[#reprobe]]). 31.5,
21.5 phase M and 30.6 are post-mod (L355) and are not inputs. No ch-bsd round (L165, L226).
{#revision-lead}

1. **D1** is recorded as superseded ([[#d1-superseded]]).
2. **The tool-event builder** is 24.6's ([[task-24.6-context-and-observation#r4]]; L128, Q34):
   `cli._tool_event_fields` becomes `stm.tool_event_fields`, called by the shell hook and by
   `rmx_focus_observe`.
3. **24.8 R5** is a pointer to the mod work: the held items left plan-24 by the user's answer
   ([[#d1-superseded]]). The rows this revision first wrote for them are at master `403d28a9`.
   Agent-start context is I1.g's.
4. **ADR 0007:** `tool.check` is a transport for the compiled table (24.6 R6); the design
   note's four questions are answered ([[#design-note]]); the plugin never carries rules or a
   `CLAUDE.md` (D8), is named `rmx` and carries the hooks module only (D10); agents become
   mod-registered in the mod work (D11); `skill.prompt` fires on 2.1.332 ([[#reprobe]] row 8).
   The ADR's dated note is [[refmatrix/adr-0007-instruction-architecture#amend-11]].
5. **The re-probe:** [[#reprobe]].
6. **Size.** The ten specs were 2,526 lines and are 1,810 (100 to 278 each). The text
   cut is at master `0044a4e3`; each spec's "Cut" or "Revision 2026-11-29" section names what
   left and why.
7. **Amended to the user's answers** (L361): [[#questions]] lists each answer and where it is
   applied; D9 to D12 record the decisions.

{#revision-list}

### The design note's four questions {#design-note}

[[design-note-tool-keyed-context-2026-11-15#open]] asked four things of this plan. ADR 0007
answered them before the mod, and the mod inherits the answers (D7):

| question | answer | where |
|---|---|---|
| the binding syntax | the unit's `bind:` (tool, pattern, who, where) | [[refmatrix/adr-0007-instruction-architecture#generation]] |
| where the rule store lives | repo files, one unit per rule, compiled to `.claude/rmx-instructions.json`; never guardrail memories | [[refmatrix/adr-0007-instruction-architecture#alternatives]] |
| how a rule is proven to fire | the unit's `fire` and `pass` fixtures, run by `rmx install-hooks --check` | [[refmatrix/adr-0007-instruction-architecture#generation]] |
| the per-session dedupe key | (`session_id`, `agent_id` or `main`, unit id, unit sha) in `stm/<session>.emitted/instructions/`, reset by the context's marker | [[refmatrix/adr-0007-instruction-architecture#once]] |

### The re-probe on Claude Code 2.1.332 {#reprobe}

rel: evidence-for -> [[#tasks]]

Each fact a spec relies on, the probe that shows it, and its state. "Batch 3" rows were run
on 2026-11-29 by this revision, headless, in an empty scratch directory with no store and no
settings change ([[mod-probe-batch3-results]]). The command for every headless row is
`claude -p --model haiku --setting-sources project --strict-mcp-config --plugin-dir <probe mod>`
with the prompt in `eval/mod_probe/batch3/`; the expected output is the named row in the mod's
`probe.log`. A `to probe` row is the lead's: it needs an interactive session, a forced
compaction, an install, or the mod types. {#reprobe-lead}

| # | fact relied on | by | probe | result |
|---|---|---|---|---|
| 1 | the hooks module loads from `--plugin-dir`, under `-p` | all | batch 3 run 2 | **yes** (2.1.332) |
| 2 | the loader accepts the module's form | 24.4, 24.5 | batch 3 run 1, and `claude plugin validate` on both forms | **new rule:** only literal `on("<event>", hook)` and `$.noun.event(...)` at the call site load; `claude plugin validate` exits 1 on the refused form and 0 on the loaded one, so it is the gate (24.4 R7) |
| 3 | `tool.check` fires for the main loop and for a foreground subagent, with `agentId` | 24.6 R6 | batch 3 runs 2, 3 | **yes** |
| 4 | a `tool.check` deny blocks and its reason reaches the model, in a subagent too | 24.6 R6 | batch 3 run 3 | **yes** |
| 5 | `tool.check` fires for background, fork and teammate loops, and interactively | 24.6 R6's stand-down | `rp2` with a background Agent call, a fork, a team; the same in a `tmux` session; expect `tool.check … agentId=` rows for each | **yes** (batch 5, 2.1.337): background, fork and teammate loops, interactively, with `agentId` ([[mod-probe-batch5-results#results]]) |
| 6 | `tool.check` can answer `ask`, and auto mode honours it | 24.6 R6 (window 1 runs in ask mode, L351) | `rp2` returning `{decision: "ask", reason}` interactively in default and auto mode; expect the prompt P2 saw | **yes** (batch 5): a prompt with the hook's reason, in default and in auto mode ([[mod-probe-batch5-results#results]]) |
| 7 | context beside an allowed call, with no decision | 24.6 R6 (`context` units) | batch 3 run 3 tried a `context` key on the verdict and on the result | **yes** (batch 5): `tool.call`'s result `context: string[]` reaches the model ([[mod-probe-batch5-results#results]]) |
| 8 | `skill.prompt` fires for a packaged skill and its rewrite reaches the model | D10; the mod work | batch 3 run 2 | **yes** (it never fired on 2.1.304) |
| 9 | a plugin's command is `/<plugin>:<name>`; `command.run` and `skill.prompt` fire for it | 24.7 d2 | batch 3 run 4 | **yes, namespaced** |
| 10 | a plugin's agents and skills are `<plugin>:<name>`; a project agent's `skills:` may name a plugin skill | 24.7 d2, d3 | P10 (2.1.331); batch 3 run 3 | **yes** |
| 11 | the agent type is on tool events | 24.6 R6 (`who: agent:<type>`) | batch 3 run 3 | **no**: `agentId` only; `agent.spawn` gives the type and its `next` the `agentId`, so the mod keeps the map (24.5 R2) |
| 12 | `agent.spawn` can add I1.g's block to a subagent's task | 24.6 event map | batch 3 run 3 (foreground); batch 2 (background) | **yes**; the parent does not see the text |
| 13 | `turn.start` / `turn.complete` carry `agentId` for a subagent | 24.6 R5 | batch 3 run 3 | **yes for both** (2.1.304: not `turn.start`) |
| 14 | `prompt.submit`, `turn.complete`, `classic.SessionStart` fire under `-p` | 24.6 event map | batch 3 runs 2 to 4 | **yes** |
| 15 | `session.measure` gives context fill per turn | the mod work (plan-19) | batch 3 run 3 | **yes** |
| 16 | `tool.describe` fires per tool, the mod's own included | the mod work (21.3) | batch 3 run 3 | **yes** |
| 17 | a mod tool registered `isDeferred: false` is offered without ToolSearch | 24.5 R2 | batch 3 run 2: the main loop called ToolSearch first; batch 4 (2.1.337): `tool.describe` and the engine's first request | **yes** (batch 4): not deferred, in the request's tool list, called with no ToolSearch first ([[mod-probe-batch4-results#results]]) |
| 18 | `turn.complete` can hold a stop for a failed check | the mod work (I1.e's Stop check on the mod) | needs the types: return forms of `turn.complete` | **to probe** |
| 19 | `session.compact` fires for a subagent's compaction, with `agentId` | 24.6 (compaction stays shell until it does) | `rp2` under `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE=20`, P5's method; expect `session.compact agentId=` | **to probe** |
| 20 | `$.env.set` at `session.start` reaches the settings hooks 24.6 guards | 24.6 R7 | batch 3 run 5 (`rp5` plus settings hooks logging the variable) | **yes** (batch 5): UserPromptSubmit, PreToolUse, PostToolUse, Stop, SubagentStop, SubagentStart, headless and interactive; SessionStart no (batch 3) ([[mod-probe-batch5-results#results]]) |
| 21 | the engine aborts any `$.http.fetch` at 30 s; rejection shapes | 24.2 R7, 24.4 R3 | batch 4 (2.1.337): `rp7` with `eval/mod_probe/batch4/mods/servers.py` | **30 s abort, unchanged**; missing and refused strings unchanged; **a path of 104 B or more now rejects ENOENT, not ENAMETOOLONG** (24.5 amendment A1: the mod checks the length before any fetch); 101 and 103 B dial; `timeoutMs` 1..600000 ([[mod-probe-batch4-results#too-long]]) |
| 22 | an installed copy against a `--plugin-dir` copy of one name: which loads | 24.7 R4 | install from a scratch marketplace (changes this machine's plugin list: the lead's, announced) | **the inline copy wins in every scope** (batch 6, scratch config dirs: installed at user, project or local scope beside a user-settings copy, only the inline copy loaded; alone the installed copy loads) ([[mod-probe-batch6-results#results]]) |
| 23 | subagents are offered and call mod tools in an interactive session | 24.8 R1 | `rp2` in `tmux`; expect `rp2_ping SERVED agentId=` | **yes** (batch 4 run 2, 2.1.337, interactive; the engine backgrounded the subagent; headless: yes, batch 3 run 3) ([[mod-probe-batch4-results#run2]]) |
| 24 | teammates see mod events and tools at all | 24.5, 24.6 | a named teammate in `tmux` (batch 4 run 2) | **yes** (2.1.337): `agent.spawn` fires with `isTeammate`, `next` adds `teammateId`; the teammate's turn events carry its `agentId` and it called a mod tool ([[mod-probe-batch4-results#run2]]; not observable headless: [[instruction-probes-2026-11-25#verdicts]]) |
| 25 | the mod's `agentId` and `tool_use_id` are the hook envelope's `agent_id` and `tool_use_id` | 24.6 d6, R6 (one once-ledger key and one dedupe key on both transports) | batch 3 run 5 | **yes for both**, main loop and a foreground subagent |
| 26 | `claude plugin validate` and `claude plugin test` exist and run with no store | 24.4 R7 | run by hand on the probe mods | **yes** (2.1.332); with no login: **yes** (batch 6, a scratch config); as an `rmxtest*` user: **to probe** |
| 27 | a plugin skill takes a local override, as the agent overlays do (Q133) | D10 | batch 3 run 6: a plugin skill `rp6:ovskill`, a project skill of the same bare name, a project overlay file the mod appends at `skill.prompt` | **yes, as an overlay through the mod:** the hook's appended project text reached the model beside the plugin's body. A same-named project skill does NOT shadow the plugin's: the two coexist as `rp6:ovskill` and `ovskill` |
| 28 | `skill.prompt` fires when an agent's `skills:` list preloads the skill, so the overlay reaches a subagent | D10 | batch 3 run 6 | **yes** (it fires at the spawn, in the parent's context); a skill a subagent invokes itself: **to probe** |
| 29 | probe 1 (Q134): `$.agent.register` exists, and how a registered agent is named | D11 | batch 3 run 6: `$.agent.register({ name, description, prompt, tools, skills })` | **yes, namespaced:** it answers `{"agent": "<plugin>:<name>"}`, and the bare name is not a type. So agents are `rmx:<role>` |
| 30b | `$.process.run`'s time cap, option names and timeout shape (Q221 q5; cited as row 30 in batch 4, L480 and 24.5 A2, before the duplicate number was seen) | 24.5 R3, R4 | batch 4 (2.1.337), headless: `rp7` `process` cases | **answered:** options `cwd, env, stdin, timeoutMs, terminal, sandbox`; 30 s default, 1..600000 or a host-check rejection; a timeout rejects `aborted: still running after <N>ms` ([[mod-probe-batch4-results#results]]) |
| 30 | probe 2 (Q134): a registered agent takes a per-project `skills:` list naming bare installer skills | D11 | batch 3 run 6 | **yes:** the bare project skill's body was preloaded |
| 31 | probe 3 (Q134): the overlay composes | D11 | batch 3 run 6: the mod reads the project's overlay file and joins it to the core in `prompt` | **yes:** the agent held the core's and the overlay's text |
| 32 | rows 29 to 31 in a background agent, interactively and for a teammate; an agent re-registered after `session.start`; its `tools:` list enforced | D11 (the mod work's spec) | `rp6` in `tmux`, with a second `$.agent.register` of the same name from a timer | **to probe** |
| N3 | `CLAUDE_CODE_PLUGIN_DIRS` in a user settings `env` block loads the mod; a project's does not | 24.7 d4 | batch 6: scratch config dirs, `-p` | **yes, and no** ([[mod-probe-batch6-results#results]]) |
| N4 | a change under the loaded folder reloads the mod in a live interactive session | 24.7 R5 | batch 6: `tmux`, the mod by the process env, its code changed mid-session | **yes, by the next turn** (`reloaded`, `session.start` ran again) |
| N5 | a `--plugin-dir` or process-env dev copy beside the user-settings copy; which copy `claude plugin test` runs | 24.7 R4, 24.4 R7 | batch 6: copies A and B of one name | **`--plugin-dir` wins; a process-env copy loses; `plugin test` tests the given copy** |
| N6 | a project's `enabledPlugins["<name>@inline"]: false` keeps the mod out (L500 q7) | 24.7 q7 | batch 6: scratch config dirs, `-p` | **yes** (a user-level `false` too) |
| N7 | a deferred mod tool named in an agent's `tools:` list is offered to it, no search step (24.8 R1 (e), L501 q1) | 24.8 R1 | batch 7: `rp10` (`ping` deferred, `pong` eager), agents with no ToolSearch | **yes** in a foreground subagent (`-p`), a background subagent and a teammate ([[mod-probe-batch7-results#results]]) |

{#reprobe-table}

## Probe results (2026-10-20) {#probes}

Records of Claude Code 2.1.304, kept as written. Where [[#reprobe]] differs (`skill.prompt`
fires, row 8; `turn.start` carries `agentId`, row 13; the loader's form rule, row 2), the
re-probe governs. {#probes-record-note}

The user, 2026-10-20: "we need to know quickly if subagents can call/use mod facilities". Run with
a throwaway mod (`probe`: registers `probe_ping` with `isDeferred: false`, logs `session.start`,
`prompt.compose` and every `tool.call` with `e.agentId`), loaded by
`claude -p --model haiku --plugin-dir <probe>` in an empty working directory. Claude Code
2.1.304; types from 2.1.293. Two runs; the second after fixing the probe's own result shape (a
tool result must be a string or content blocks, not an object). {#probes-method}

| probe | result | evidence |
|---|---|---|
| a subagent is offered a mod-registered tool | **yes**, directly callable (not deferred) | the subagent listed `mcp__probe__probe_ping` among its directly callable tools |
| a subagent can call it and the mod serves it | **yes** | subagent received `pong agentId=a11f3ed3e25cbe62d`; log `probe_ping SERVED agentId=a11f3ed3e25cbe62d` |
| mod `tool.call` hooks observe a subagent's own tool calls | **yes**, tagged with its `agentId` | log `tool.call tool=Bash agentId=a445ab33af8988980`, `tool=SubagentHandback agentId=…` |
| `session.start`, `prompt.compose`, `tool.call` fire under `claude -p` | **yes** | `session.start interactive=false`; compose and tool.call rows |
| `prompt.compose` fires for a SUBAGENT's model requests | **no** — it fired only for the main loop's three requests | no compose row between the Agent call and the handback in either run |

**Consequences.** (1) 24.8's P-sub-tools passes for tools and observation: subagents keep refmatrix
tools without `rmx mcp`. (2) 24.6 cannot rely on `prompt.compose` (or, until probed,
`prompt.section` / `prompt.context`) to inject context into a subagent; subagent context must come
from the tool path (the agent calls `rmx_context`), the agent definition, or an `agent.spawn` hook
— probe `agent.spawn` / `skill.prompt` before 24.6 is built. (3) STM attribution can use
`e.agentId` directly — the subagent-differentiation ladder in 19.0 gets a ground-truth key.
(4) Not yet probed: `$.state` sharing between parent and subagent, background agents and
teammates, interactive (non-`-p`) parity. {#probes-consequences}

### Batch 2 (2026-10-20) {#probes-batch2}

Run with throwaway mods on Claude Code 2.1.304 (`--model haiku`; `-p` runs with
`--setting-sources project --strict-mcp-config`; probe 8 interactive under `screen`). Full write-up
and logs: [[mod-probe-batch2-results]] (`eval/mod_probe/batch2/batch2-results.md`) and the
`eval/mod_probe/batch2/` logs beside it (committed, redacted). {#probes-batch2-method}

| probe | result | evidence (batch2-results.md section, log line) |
|---|---|---|
| `$.state` and `$.session.id()` main ↔ subagent | **shared** (foreground and background) | #p1: `rp_get agentId=a4c396546e64ce27e sid=64f3f96f-… value="MAIN-WAS-HERE" ver=1` |
| subagent context routes | **reach the subagent:** `agent.spawn` prompt rewrite, `session.append` rewrite of the subagent's `door=prompt` row, `$.session.append({ agentId })`, `prompt.context` blocks (computed once, shared). **Do not fire for it:** `prompt.section`, `prompt.compose`. `skill.prompt` never fired: **UNKNOWN** | #p2: subagent quoted `MOD-SPAWN`, `PELICAN`, `OSPREY`, `HERON`; `prompt.section` rows only at 18:50:09.329 |
| subagent turn attribution | `turn.step` and `turn.complete` carry `agentId`; `turn.start` fires **without** one | #p2: `turn.step agentId=a4c396546e64ce27e idx=0`; `turn.complete agentId=a4c396546e64ce27e reason=answer` |
| background agent | behaves like a subagent: tools served, hooks see it, all four routes land | #p3: `agent.spawn … bg=true`; `rp_ping agentId=a3e23341b458ceedd n=5` |
| settings hook sees `$.env.set` | **yes** under `-p` (and the Bash tool does) | #p4: `settings-hook.out: RMX_MOD_PROBE=[1]` |
| `$.http.fetch` failure shape | `HooksError`, no `code`; the errno only in the message: `failed: ENOENT: ENOENT: …`, `ECONNREFUSED`, `ENAMETOOLONG` (124-byte path), each in 1-2 ms | #p5 table, cases a-c |
| a hung fetch | the engine aborts ANY fetch at 30 s: `aborted: no complete answer within 30000ms`; a race timer does not cancel it; the hook budget clock pauses during `$` calls; `HttpInit` has no signal | #p5 cases d, d2 (30003 ms / 30010 ms) |
| two plugin dirs with one name | **first wins**; the second logs `hooks module not loaded: another plugin of that name loads first` | #p6 |
| plugin vs MCP server of the same name | `$.tool.register` **throws** ("the session already has an MCP server named …"), which skips the rest of that `session.start` hook; the plugin's `tool.call` hook still **intercepts** `mcp__<name>__*` calls; unhooked tools pass to the server | #p7: `session.start hook skipped: threw pc: $.tool.register: …` |
| interactive `/clear` | `session.end` reason `clear`, no `session.start`, a new `$.session.id()`, `$.clock.every` survives, **`$.state` wiped**; `prompt.context` re-fires at the next prompt; `prompt.section` re-runs every prompt interactively | #p8: `session.end reason=clear …`, `tick 24 sid=62d27609-…`, `rp_get value=undefined ver=0` |
| not tested | an installed plugin vs a `--plugin-dir` copy of one name; a socket path of exactly 101 or 104 bytes | #p5, #p6 |

## The user's answers (L361, 2026-11-29) {#questions}

The nine questions this revision put to the user, as answered one by one (Q131 to Q139 in
[[ledger-questions]]; the ruling is L361 in [[ledger-rulings#rulings]]). The first text of each
question, with its options, is at master `403d28a9`. {#questions-lead}

- **Q131, the held items (D1, 24.8 R5).** They move into the mod work and are specified with
  it; the mod work is fully specified before it is implemented; 24.8 keeps a pointer. Applied:
  [[#d1-superseded]], [[#mod-work]]; 24.8 R5. {#q-held}
- **Q132, `tool.check` and the shell dispatcher.** (a): built over the compiled table, off
  until re-probe rows 5 to 7 read yes; then the shell dispatcher stands down. Applied: 24.6 R6.
  {#q-check}
- **Q133, what the plugin carries.** The hooks module only; the plugin is named `rmx`; if a
  plugin skill takes a local override, skills may move into the plugin. Applied: D10; 24.7 d1,
  d2; [[#reprobe]] rows 27, 28. {#q-carrier}
- **Q134, agents.** The target is mod-registered agents, switched once probes 2 and 3 pass;
  names `rmx:<role>` without `ch-` if namespaced, else `rmx-<role>`. Applied: D11, [[#agents]];
  24.7 d3; [[#reprobe]] rows 29 to 32. {#q-agents}
- **Q135, 24.0's form.** (a): I1.b0's harness, two runs, no `src/`. Applied: 24.0. {#q-240}
- **Q136, confirming a write the mod replays.** (b): 24.2 builds the catalog key table; the
  move is one-way, so breaking changes are expected. Applied: D9, [[#breaks]]; 24.2 d10, R8;
  24.2a R14; 24.4 R1; 24.5 d10. {#q-keys}
- **Q137, the pane and the bus wake.** (a): the mod work, with A1 (c). Applied: [[#mod-work]];
  24.3, 24.5. {#q-g5}
- **Q138, Agent, SendMessage and MCP calls on the ring.** The ring stays tool-name-only; the
  full text goes to a session log keyed by `tool_use_id`. Applied: D12; 24.6 d5, R9. {#q-ring}
- **Q139, the handoff on the mod path.** (a): the entries stay shell. Applied: 24.6's event
  map. {#q-handoff}

### Still open {#open}

Nothing is open. The one question below (raised by the answer to Q133; it touches 24.4 d4,
24.5's tool matcher and 24.8 R7) was answered 2026-11-30 by L364 (Q140 = a): the tools are
`mcp__rmx__<verb>`, the form the specs were written on. It stays as the record. {#open-lead}

1. **The mod's tool names.** A mod's tools are listed under its plugin's name, so with the
   plugin named `rmx` every tool changes from `mcp__refmatrix__rmx_context` to
   `mcp__rmx__…` whatever is chosen here ([[#reprobe]] row 1's run: `mcp__rp2__rp2_ping` on
   server `rp2`). (a) *Recommended:* `mcp__rmx__context`: the mod registers each verb without
   its `rmx_` prefix, by the rule the user gave for agents (the namespace already keeps the
   name unique). The verbs keep their names in `VERBS`, on the CLI and for other MCP clients.
   (b) `mcp__rmx__rmx_context`: the verb name unchanged. Either way 24.8 sweeps agent `tools:`
   lists, units, skills, commands, the capture matcher and docs to the new names (D9). The
   specs are written on (a). {#open-tool-names}

## Out of scope {#out-of-scope}

- Making `scan-prompt` or `memory recall` faster: their cost is daemon work
  ([[exploration-claude-code-mod-transport#measured-work]]).
- Rewriting the engine, CLI, launchd services or evals out of Python.
- The mod work ([[#mod-work]]): specified and built after this plan, not in it.
