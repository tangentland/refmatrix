---
gmd: "0.1"
id: task-24.8-retire-mcp-and-retarget
title: "Task 24.8: rmx mcp leaves the Claude Code path (it stays for other MCP clients), .mcp.json goes, every mcp__refmatrix__ tool name is swept to the mod's, and the held items are pointed at the mod work"
tags: [task, plan-24, mcp, retire, retarget, plan-16, plan-19, plan-21, plan-10]
metadata:
  node_type: task
  status: approved
  created: 2026-10-20
  updated: 2026-12-06
---

# Task 24.8: retire `rmx mcp` on the Claude Code path; sweep the tool names {#root}

> Plan: [[plan-24-mod-transport]]
> Status: Approved by the user 2026-11-30 (L365); revised for build 2026-12-06
> ([[#rev-2026-12-06]]: every cited name checked against master `7d84ab0b` (24.5 merged; 24.6
> and 24.7 approved for build, L497, L500), the tool names as 24.5 registers them, R1's gate
> read against the probe records, R7's census, the RED list). The user's answers are applied
> (L361: Q131, Q133; L364: Q140).
> **`rmx mcp` stays.** It stays a command (`rmx mcp`) and a module (`src/refmatrix/mcp.py`) for
> every MCP client other than Claude Code (d1; the user confirmed it 2026-12-06). Only the
> Claude Code path moves to the mod.
> Open: re-probe row N7 and AC-4's spawn (the lead's, [[#rev-gate]]); the questions in
> [[#rev-questions]]. Re-specified 2026-11-29 ([[#cut]]); the r4 text is at master `0044a4e3`.
> Depends on: [[task-24.7-distribution]] (the deploy copy loads in every session, its d4),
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
| d1 | `rmx mcp` STAYS as a command and a module for every MCP client other than Claude Code (the user confirmed it 2026-12-06). It is removed from the Claude Code path only: no `.mcp.json` here, no installer or doc that tells Claude Code to run it | refmatrix is usable from any MCP client; `mcp.py` is a thin adapter over the same verbs, held by the parity gate |
| d2 | The retirement is GATED on evidence that mod tools serve every context MCP tools serve today | removing MCP before the mod is shown to would take tools away |
| d3 | The `claude/channel` bus bridge stays in `mcp.py` for MCP clients | it is a capability of the MCP transport |
| d4 | The pid-pointer ladder and `_LONG_LIVED` are KEPT | the shell fallback and non-Claude-Code clients still need them; G1 retires the ladder on the Claude Code path only |
| d5 | Tool names CHANGE: `mcp__refmatrix__rmx_<v>` becomes the mod's `mcp__rmx__<v>`, the verb's name without `rmx_` (L364, Q140 (a); 24.4 d4), and nothing keeps the old one alive on Claude Code. This task sweeps every place that names a tool (R7) in the commit that removes the server | the user, L361: the plugin is `rmx` (Q133), and the move is one-way, so breaking changes are expected (Q136; plan D9); L364 fixed the form. r4's d5 kept the names to spare the sweep |
| d6 | The held items get a pointer, not rows and not rewrites | the user, L361 (Q131): they move into the mod work and are specified with it |

## Requirements {#requirements}

1. **R1, the gate (d2).** Before any change, the summary cites each of these with its record:
   (a) a subagent calls a mod tool named in its `tools:` list, headless
   ([[mod-probe-batch3-results#results]] row 12, batch 3 run 3); (b) the main loop reaches the
   mod's tools as it reaches MCP's today: deferred, found by ToolSearch, served by the store
   ([[mod-probe-batch4-results#ac8]] case 1; [[plan-24-mod-transport#reprobe]] row 17 shows that
   a tool registered `isDeferred: false` is offered with no search); (c) subagents are served in
   an interactive session (row 23); (d) teammates are served (row 24); (e) re-probe row N7
   ([[#rev-gate]]): a tool the mod registers deferred, named in an agent's `tools:` list, is
   offered to that agent and served with no ToolSearch step, as a foreground subagent headless,
   a background one interactively, and a teammate. The records for (a), (c) and (d) used tools
   registered `isDeferred: false`; 24.5 registers all 40 deferred. A negative on any stops this
   task; the finding goes to the plan and the user decides (q1 holds the recommended answer
   for (e)). {#r1}
2. **R2, `.mcp.json`.** Delete the tracked file: its only entry is the `refmatrix` server, and
   the committed command is this workstation's `.venv-eval/bin/rmx` (since `21b4adeb`), so the
   deletion leaves no uncommitted edit behind. The commit acts on the dev tree at its merge, not
   at a deploy (bug-492's class): it merges only after the lead's sessions on this machine load
   the deploy copy (24.7 d4, `rmx mod enable`) at a release that carries 24.5 to 24.7, and
   `rmx mod status` shows a mod row (`invocation: "mod"`, 24.7 R3) for a session; the summary
   records that session. Until the merge the two coexist under different names and a session
   lists both tool sets (24.5 d13). `install.sh`'s copy fallback stops naming `.mcp.json`. A
   consumer project's own `refmatrix` server entry goes at that project's install window,
   together with its agents' lists (R7; q6). {#r2}
3. **R3, docs.** `CLAUDE.md` `#mcp-servers`: Claude Code reaches rmx through the mod (24.7's
   deploy copy; `rmx mod status`), with no `/mcp` reconnect after a deploy; `rmx mcp` is for
   other MCP clients. `CLAUDE.md` `#write-decisions` names the mod's `mcp__rmx__focus_note`, not
   "the `refmatrix` MCP tool". `docs/INTEGRATION.md`: under `## Claude Code integration`, a new
   section "The mod's tools", anchor `claude-code-mod` (the plugin `rmx`, tools `mcp__rmx__<v>`,
   deferred, 24.7's install line); and a new top-level section "Other MCP clients", anchor
   `other-mcp-clients`, holding `rmx mcp`'s `.mcp.json` snippet, the one place it appears. `docs/SYSTEM.md` and
   `docs/ARCHITECTURE.md` gain the two HTTP tiers and the mod, pointing at
   [[refmatrix/adr-0008-two-tier-verb-host]]; `SYSTEM.md`'s "HTTP is the hub's web UI" is
   corrected. `SETUP.md` drops its four `.mcp.json` passages (the scaffold no longer ships the
   file). The `rmx mcp` command's help (`cli/hub_cmds.py` `mcp_cmd`) and `mcp.py`'s module
   docstring say "for MCP clients other than Claude Code"; the CLI tree in
   `docs/ARCHITECTURE.md` is re-rendered (`scripts/gen-cli-tree.py`). The generated briefing
   (`hooks.CLAUDE_BRIEFING`) names `mcp__rmx__focus_note` where it names "a refmatrix MCP server".
   The memory `feedback_mcp_server_reload_and_orphans` is amended by the lead (a new memory with
   `rel: amends`), and `feedback_mcp_first_agent_stm` if the lead agrees (it names the MCP tools
   as the model's surface). {#r3}
4. **R4, no Claude Code caller of `rmx mcp`.** One parametrized test walks `hooks.py`'s render,
   every file under `src/refmatrix/templates/`, `install.sh`, the repo root (no `.mcp.json`:
   `install.sh`'s rsync copies the root into a new project), `rmx mcp --help`, and `CLAUDE.md`,
   `README.md` and `docs/INTEGRATION.md` (an `rmx mcp` server snippet only under
   `#other-mcp-clients`). It finds no `.mcp.json` writer, no `rmx mcp` server entry and no
   instruction to configure `rmx mcp` for Claude Code, and each site has a planted case it fails
   on. {#r4}
5. **R5, the held items: a pointer (d6).** They are the mod work's:
   [[plan-24-mod-transport#mod-work]]. Nothing here specifies or rewrites one. {#r5}
6. **R6, the other facilities.** The follow-up facilities of
   [[exploration-claude-code-mod-transport#facilities]] stay listed there for the mod work.
   The `tool.check` port of the shell guards is dead: 24.6 R6 replaced it. {#r6}
7. **R7, the tool-name sweep (d5).** The rule is L364's: `mcp__refmatrix__rmx_<v>` becomes
   `mcp__rmx__<v>`, and the capture matcher's `mcp__refmatrix__.*` becomes `mcp__rmx__.*`
   ([[#rev-names]]). In the commit that removes `.mcp.json`, the sites are [[#rev-census]]'s:
   the eleven agent templates' `tools:` lists (`src/refmatrix/templates/agents/`, seven tools
   each) and the template prose that names "the refmatrix MCP tool(s)" (`ch-runner.md`,
   `ch-builder.md`, `commands/ch-specify.md`); `hooks.FOCUS_CAPTURE_MATCHER`;
   `use_observations.bucket` (an `mcp__rmx__<v>` whose `rmx_<v>` is in `_MCP_READ_TOOLS` is a
   `search`; q3); `PROJECT_PROFILE.md` `#corpus`; `scripts/score-injection-blocks.py` (it reads
   past transcripts, so it takes both prefixes) and `eval/hook_cost/harness.py`'s candidate; and
   the generated copies, re-rendered in the same commit: `.claude/agents/*.md`,
   `.claude/commands/ch-specify.md` and `.claude/settings.json` by `rmx install-hooks --apply`,
   README's hooks table by `scripts/gen-cli-tree.py`. Each other project's copies change at its
   next `--apply`. No unit, skill, check or trigger names `mcp__refmatrix__`, and no unit binds
   an MCP tool. A guard finds no `mcp__refmatrix__` in the templates, the units or the hook
   render, and requires every `mcp__` tool a rendered agent's `tools:` names to be `mcp__rmx__<t>`
   with `rmx_<t>` a model verb (q4); each fails on a planted case. An agent's list and the server
   it names change together: a list naming a tool that no longer exists loses it silently.
   Records (`workflow/`, `eval/mod_probe/`) are not swept; memories that name the tools are the
   lead's. {#r7}

## Acceptance criteria {#acceptance}

1. **AC-1 (R1).** The summary cites R1's (a) to (e), each positive with its record, or the task
   is closed blocked with the user's decision recorded. {#ac-1}
2. **AC-2 (R2, R4).** `.mcp.json` is gone from the tree and `install.sh` names it nowhere; R4's
   walk finds no Claude Code `rmx mcp` caller and fails on each planted one; the MCP test files
   still pass (`tests/test_mcp_*.py`, `tests/test_phase8_mcp_sched.py`: the server works for other
   clients); the summary names the session R2 records. {#ac-2}
3. **AC-3 (R3).** `./scripts/lint-gmd.sh` is clean; R4's walk holds the `rmx mcp` snippet under
   `docs/INTEGRATION.md` `#other-mcp-clients` only; the briefing test names the mod's tool;
   `tests/test_docs_generated.py` passes after the re-render. {#ac-3}
4. **AC-4 (R7).** After the sweep no template, unit or generated hook entry names
   `mcp__refmatrix__`, and every MCP tool a rendered agent names is a mod tool; each guard fails
   on its planted case; the capture test and the bucket test pass on `mcp__rmx__context`; a
   packaged agent (`ch-architect`) spawned in a scratch project with the mod live is offered the
   tools its `tools:` list names and calls one (row N7's method, on GREEN's commit: the lead's
   record); `rmx install-hooks --check` is clean after `--apply`. {#ac-4}

## Tests and files {#files}

R4's walk and R7's template and render guard extend the hook render tests
(`tests/test_hooks.py`); the agent `tools:` guard extends `tests/test_composition.py` (the agent
render); the capture case is `tests/test_stm.py`'s; the bucket case `tests/test_use_observations.py`'s.
The RED list is [[#red-list]]. {#test-strategy}

| file | change |
|---|---|
| `.mcp.json` | deleted (R2) |
| `install.sh` | `.mcp.json` leaves the copy fallback's list (R2, R4) |
| `CLAUDE.md`, `docs/INTEGRATION.md`, `docs/SYSTEM.md`, `docs/ARCHITECTURE.md`, `SETUP.md`; `src/refmatrix/cli/hub_cmds.py` (`mcp_cmd`'s help), `src/refmatrix/mcp.py` (its docstring), `hooks.CLAUDE_BRIEFING` | R3 |
| `src/refmatrix/templates/` (agents, `commands/ch-specify.md`), `src/refmatrix/hooks.py`, `src/refmatrix/use_observations.py`, `.claude/PROJECT_PROFILE.md`, `scripts/score-injection-blocks.py`, `eval/hook_cost/harness.py` | R7 |
| `.claude/agents/*.md`, `.claude/commands/ch-specify.md`, `.claude/settings.json`, `README.md` (hooks table), `docs/ARCHITECTURE.md` (CLI tree) | re-rendered, never hand-edited (R3, R7) |
| `tests/test_hooks.py`, `tests/test_composition.py`, `tests/test_stm.py`, `tests/test_use_observations.py`, `tests/test_compaction_handoff.py` | RED ([[#red-list]]) |
| not changed: `src/refmatrix/mcp.py`'s tools and the channel bridge, `verbs.py`'s ladder and `_LONG_LIVED`, `scripts/checks/no-local-mcp.sh` and its unit | d1, d3, d4; [[#rev-table]] row 8 |

## Cut on 2026-11-29 {#cut}

| r4 item | why it left |
|---|---|
| rewriting eleven held specs onto the mod, "reviewed by ch-bsd like any spec" (R5, d6, R6, AC-4) | D1 is superseded and the held items left plan-24 for the mod work (L361, Q131); the rows this revision first wrote are at master `403d28a9` |
| "tool names do not change" (d5) | the plugin is `rmx`; breaking changes are expected (plan D9) |
| the sixteen-candidate table (R7) | its rows are decisions now, or the mod work's; the rest stay in the exploration |
| `eval/mod_probe/interactive.json` as the gate's file | the gate reads the plan's re-probe rows |

New since r4: R7, the sweep. {#cut-new}

## Revision 2026-12-06 (for build: 24.5 merged, the tool names, R1's records, the sweep's census, the RED list) {#rev-2026-12-06}

rel: derives-from -> [[ledger-rulings#rulings]]
rel: depends-on -> [[task-24.5-mod-core#rev-2026-12-04]]
rel: depends-on -> [[task-24.7-distribution#rev-2026-12-05]]
rel: depends-on -> [[task-24.6-context-and-observation#rev-2026-12-05]]
rel: derives-from -> [[mod-probe-batch3-results]]
rel: derives-from -> [[mod-probe-batch4-results]]
rel: derives-from -> [[mod-probe-batch5-results]]
rel: related-to -> [[reference_claude_code_mod_probe_facts_2_1_337]]
rel: related-to -> [[bug_registry#bug-492]]

L476 runs plan-24 in order; this is 24.8's revision for build (arch-248), as 24.5's, 24.6's and
24.7's were. Every name, file, field and command the spec cites was checked with `rg -n` over
the tree at `7d84ab0b` (master: 24.5 merged; 24.6 and 24.7 approved for build, L497 and L500).
The engine facts come from the probe records and the 2.1.337 probe-facts memory. Orientation:
the memory recall found no memory on 24.8 or the sweep (the 2.1.337 facts and
`feedback_mcp_server_reload_and_orphans` were read as named); `FOCUS_CAPTURE_MATCHER` has one
definition (`hooks.py:142`) and two render sites (`:533`, `:537`); `mcp.py` builds its tools from
`VERBS` with `surface == "model"` (`mcp.py:179`), the same set `modgen` exports to the mod; the
`generated-config` family's nearest row is bug-492 (the dev tree's generated config runs ahead
of the deploy), which sets R2's order. A row marked ARCH-DRIFT is in another owner's text and is
not edited here. {#rev-lead}

| # | kind | point | at `7d84ab0b` | change |
|---|---|---|---|---|
| 1 | the user, 2026-12-06 | d1 | `rmx mcp` is `cli/hub_cmds.py:385` over `mcp.serve_stdio` | the header and d1 say it plainly: it stays for every other MCP client; only the Claude Code path moves |
| 2 | L364 | the header's "Open: the form of the mod's tool names"; d5 "the mod's name (24.4 d4)" | Q140 = (a), `mcp__rmx__<v>`; plan-24 `#open` and 24.4 d4 still read "open" (ARCH-DRIFT, the lead's) | the header drops it; d5 and R7 state the rule ([[#rev-names]]) |
| 3 | drift | R1 and AC-4 cite "row 12" of [[plan-24-mod-transport#reprobe]] for "a subagent calls mod tools (headless)" | that table's row 12 is "`agent.spawn` can add I1.g's block"; the subagent call is row 12 of [[mod-probe-batch3-results#results]] (run 3: `rp2_ping SERVED agentId=a611c05b95f2e82e5`) | R1 (a) and AC-4 cite the batch 3 row |
| 4 | drift | R1: "the main loop is offered them without a search step" (row 17) | row 17 (batch 4 run 1) is a tool registered `isDeferred: false`; 24.5 registers all 40 `isDeferred: true` (`mod/src/generated/verbs.ts`, 40 of 40); MCP's tools are deferred too: in [[mod-probe-batch4-results#ac8]] case 1 the main loop reached `mcp__rmx__context` and `mcp__refmatrix__t` by one `ToolSearch select:` (`total_deferred_tools: 56`) and the store answered | R1 (b): parity with MCP today, cited to #ac8 case 1; row 17 is the eager remedy q1 names |
| 5 | drift | R1: rows 23, 24 (and batch 3 row 12) | yes on 2.1.337, each with a tool registered `isDeferred: false` (`batch3/mods/rp2/hooks/register.ts:10`, the 2.1.304 probe's `probe_ping`); no record shows a DEFERRED mod tool named in an agent's `tools:` offered to it. MCP today: this revision's own session (a teammate of type `ch-architect`) was offered its seven `mcp__refmatrix__` tools with their schemas, with no ToolSearch | R1 (e): proposed row N7 ([[#rev-gate]]); q1 |
| 6 | drift (bug-492's class) | R2: when the deletion takes effect | the commit deletes `.mcp.json` and rewrites `.claude/agents/` in the dev tree at its merge; the deploy copy loads only after 24.7's `rmx mod enable` (d4) at a release that carries the mod; bug-492: a generated config the dev tree runs before the deploy carries what it names | R2: merge only after the lead's sessions load the deploy copy and `rmx mod status` shows a mod row |
| 7 | drift | R2: "`rmx mod status` shows the tools served by the mod" | 24.7 R3 (approved, not built): `status` reads the newest `invocation: "mod"` row per session (`mod_version`, `mod_provenance`); it lists no tools | R2: "shows a mod row for a session" |
| 8 | drift | the brief and `CLAUDE.md:179-181`: the `.venv-eval` pointer "stays uncommitted" | `.mcp.json` at `7d84ab0b` names `/Users/tholley/claude_tools/refmatrix/.venv-eval/bin/rmx`, committed in `21b4adeb` (2026-07-23); the dev tree has no diff; `no-local-mcp` (I1.e, R033, `scripts/checks/no-local-mcp.sh`) runs only when `.mcp.json` is among a commit's files, so it never judged it, and it passes a commit that deletes the file (`:6`) | R2: the deletion leaves no edit behind; R3 rewrites `#mcp-servers`; `no-local-mcp` is kept (it fires if the dev pointer is ever re-added) |
| 9 | drift | R4: the walk's sites (render, templates, `install.sh`) | the render and the templates name neither `.mcp.json` nor `rmx mcp`; `install.sh:89` lists `.mcp.json` in the copy fallback, and its rsync branch (`:81`) copies the repo root (`TEMPLATE_ROOT="$ROOT"`, `:53`), so a project scaffolded today receives this workstation's absolute `.venv-eval` path; `rmx mcp --help` (`cli/hub_cmds.py:387`) and `mcp.py:10` say "Configure in Claude Code as an MCP server" | R4: the walk adds the repo root, `rmx mcp --help` and the docs; R2: `install.sh:89` loses `.mcp.json`; R3 rewords both docstrings |
| 10 | drift | R3 and AC-3: `docs/INTEGRATION.md` "with its `.mcp.json` snippet under that heading" | INTEGRATION.md has no MCP snippet and no non-Claude-Code heading; its one `rmx mcp` line is `:442` (`#vanished-cwd`) | R3 names the two new sections, `#claude-code-mod` and `#other-mcp-clients` |
| 11 | drift | R3: `docs/SYSTEM.md`, `docs/ARCHITECTURE.md` | neither has the HTTP tiers or the mod; `SYSTEM.md:254` says HTTP is the hub's web UI; 24.2's ADR is `refmatrix/adr-0008-two-tier-verb-host`; the CLI tree (`ARCHITECTURE.md:445`) renders `rmx mcp`'s help (`test_docs_generated.py:33`; bug-512) | R3: the ADR named, `:254` corrected, the tree re-rendered |
| 12 | drift | R3: the docs set | `SETUP.md:58,72,93-103,245` describe a `.mcp.json` (cat-herder's server set) the scaffold copies | R3 drops the four passages |
| 13 | drift | R3: the generated briefing | `hooks.CLAUDE_BRIEFING` (`hooks.py:2286-2294`) says "With a refmatrix MCP server connected, call its tool: `rmx_focus_note(…)`"; `test_hooks.py:869` asserts `rmx_focus_note` comes first | R3 names `mcp__rmx__focus_note`; RED moves the test ([[#red-list]] 11) |
| 14 | drift | R7: "in `CLAUDE.md`, `PROJECT_PROFILE.md` and `docs/INTEGRATION.md`" | `mcp__refmatrix__` appears in `PROJECT_PROFILE.md:103` only; `CLAUDE.md` names none (`:204` says "the `refmatrix` MCP tool `rmx_focus_note`"); INTEGRATION.md none | R7: the profile's `#corpus` (`:100-103`); `CLAUDE.md:204` under R3 |
| 15 | drift | R7: "in units' binds and reasons, in skills and commands" | no unit, skill, check, trigger or command names `mcp__refmatrix__`, and no unit's `tool:` bind is an MCP tool; prose names "the refmatrix MCP tool(s)" by verb in `templates/agents/ch-runner.md:23`, `ch-builder.md:23` and `templates/commands/ch-specify.md:28-29` | R7: those prose sites; units: none |
| 16 | drift | a `src/` site R7 did not name | `use_observations.py:809-810` `bucket`: `mcp__refmatrix__` plus `_MCP_READ_TOOLS` (`rmx_…`) is `search`; the mod's `mcp__rmx__context` falls to `other` | R7 adds `bucket`; q3 (when) |
| 17 | drift | the generated copies R7 did not name | `.claude/settings.json:14,235` (rendered from `FOCUS_CAPTURE_MATCHER`; `tests/test_repo_hooks_in_sync.py`); README's hooks table `:339,360` (`test_docs_generated.py:40`); `.claude/agents/*.md` (the `tools:` line, `:12`; `gmd-curator.md:23`; 11 files) and `.claude/commands/ch-specify.md` (`install-hooks --check`) | R7: re-rendered in the same commit |
| 18 | drift | R7's guard: "finds no `mcp__refmatrix__`" | no test holds an agent's `tools:` against the tools served (`rg` over `tests/`: none); an absent prefix passes a typo or a later verb rename, the silent loss R7 names | R7, AC-4: the positive check (q4) |
| 19 | drift | tests that name the old tool | `tests/test_stm.py:326,332` (`test_capture_records_spawns_textless[mcp__refmatrix__rmx_context]`, through the generated matcher: it fails once the matcher is swept); `tests/test_compaction_handoff.py:80,888` (the read gate's matcher is every tool: either name passes) | RED renames all four ([[#red-list]] 9, 12) |
| 20 | drift | scripts and eval | `scripts/score-injection-blocks.py:393` reads 30 days of transcripts (history); `eval/hook_cost/harness.py:48` is a fixture candidate (`_tool_for` takes the first full match, `Bash`, before it) | R7: the script takes both prefixes; the candidate is swept |
| 21 | 24.6 R2, its row 11 | the window between 24.6's merge and 24.8's | 24.6's `tool.call` observes the mod's own tools under their `mcp__rmx__` names; `bucket` counts them `other` until R7 lands, across at least the 24.7 deploy | q3 |
| 22 | d3 | the `claude/channel` bridge stays in `mcp.py` | with `.mcp.json` gone no Claude Code session receives bus pushes (`mcp.py:240,283`); the wake and `rmx_bus_wait` are the mod work's (Q137) | q2 |
| 23 | held | the rest | `_LONG_LIVED` and the pid-pointer ladder (`verbs.py:1075,1126-1198`); the 40 model verbs are `mcp.TOOLS` and the mod's `TOOLS`, so every old name has one new name; the seven agent tools are all registered (`verbs.ts`: `context`, `query`, `search`, `memory_recall`, `graph`, `locate`, `where`); 24.5 d13; [[plan-24-mod-transport#mod-work]]; [[exploration-claude-code-mod-transport#facilities]]; the eight MCP test files; `rmx install-hooks --check`; plan-24 `#reprobe` numbers two rows 30 (ARCH-DRIFT, the lead's) | no change |

{#rev-table}

### The tool names {#rev-names}

L364 (Q140 = (a)) fixed the form and 24.5 built it, so R7 sweeps to it:

- **The rule.** `modgen` registers each model verb under its name without `rmx_` and fails
  generation for a verb without the prefix (`modgen.py:83-88`, "d4, L364"); the plugin is `rmx`
  (`mod/.claude-plugin/plugin.json:2`, `mod/src/session.ts:9`), so a tool lists as
  `mcp__rmx__<v>` (`TOOL_PREFIX`, `session.ts:10`) and serves verb `rmx_<v>`
  (`route.ts:34` `verbOfTool`). {#rev-names-rule}
- **2.1.337 shows it.** [[mod-probe-batch4-results#ac8]] case 1: 40 `tool.register` by `rmx`;
  `tool.describe tool=mcp__rmx__context provider={"plugin":"rmx@inline"} isDeferred=true`, beside
  the MCP server's `mcp__refmatrix__t` (provider `mcp:refmatrix`); the call reached the store's
  socket at `/v1/verbs/rmx_context`. {#rev-names-shown}
- **One to one.** `mcp.py`'s tools are `VERBS` with `surface == "model"` (`mcp.py:179`), the set
  the mod registers, so `mcp__refmatrix__rmx_<v>` maps to exactly `mcp__rmx__<v>`; the agents'
  seven become `mcp__rmx__context`, `…__query`, `…__search`, `…__memory_recall`, `…__graph`,
  `…__locate`, `…__where`. The matcher's `mcp__refmatrix__.*` becomes `mcp__rmx__.*`. {#rev-names-map}

### R1's gate: what each fact rests on {#rev-gate}

| fact | record | state |
|---|---|---|
| (a) a subagent calls a mod tool named in its `tools:`, headless | [[mod-probe-batch3-results#results]] row 12 (2.1.332, run 3) | **yes**, an eager tool |
| (b) the main loop reaches the mod's tools as it reaches MCP's | [[mod-probe-batch4-results#ac8]] case 1 (2.1.337, 24.5's mod): both deferred, one ToolSearch, both served; plan row 17: an eager tool is offered with no search | **yes** (parity) |
| (c) subagents are served interactively | plan row 23, [[mod-probe-batch4-results#run2]] | **yes**, an eager tool (the engine backgrounded the subagent) |
| (d) teammates are served | plan row 24, [[mod-probe-batch4-results#run2]] | **yes**, an eager tool |
| (e) a deferred mod tool named in an agent's `tools:` is offered and served, no ToolSearch | none | **to probe: row N7, proposed (the lead's)** |

{#rev-gate-table}

**Row N7, proposed (the lead's; ARCH-DRIFT in plan-24 `#reprobe`).** 24.5's mod as merged (a
`git archive` of `mod/`, its 40 tools deferred) by `--plugin-dir`, in a scratch project with a
throwaway store, and a project agent `n7agent` whose `tools:` is `Bash, mcp__rmx__context` (no
`ToolSearch`): (1) a foreground subagent under `-p`; (2) a background subagent interactively in
`tmux`; (3) a named teammate; each asked to call `mcp__rmx__context`. Expect for each a
`tool.call tool=mcp__rmx__context` with the loop's `agentId` and no ToolSearch row before it,
and the store's answer. The control is the same agent with `mcp__refmatrix__rmx_context` against
`rmx mcp`. A no in any loop is R1's negative; q1 holds the recommended answer. AC-4's spawn is
the same method on GREEN's commit with a packaged agent (`ch-architect`). {#rev-n7}

### R7's census {#rev-census}

`rg -n "mcp__refmatrix__" --hidden` over the tree at `7d84ab0b` (`.git` excluded): **102 lines
in 61 files** (222 names). 37 lines in 31 files are swept; 65 lines in 30 files are records and
stay. Grouped by owner: {#rev-census-lead}

| group (owner) | sites | lines | what happens |
|---|---|---|---|
| templates: agents (GREEN) | `src/refmatrix/templates/agents/*.md`, the `tools:` line (`:11`; `gmd-curator.md:22`), seven tools each | 11 (77 names) | swept |
| hooks (GREEN) | `src/refmatrix/hooks.py:141,143` (`FOCUS_CAPTURE_MATCHER` and its comment) | 2 | swept |
| other `src/` (GREEN) | `src/refmatrix/use_observations.py:809,810` (`bucket`) | 2 | swept (q3) |
| units, skills, checks, triggers, commands (GREEN) | none by name; prose naming "the refmatrix MCP tool(s)": `templates/agents/ch-runner.md:23`, `ch-builder.md:23`, `templates/commands/ch-specify.md:28-29`; `hooks.CLAUDE_BRIEFING` (`hooks.py:2286-2294`) | 0 | the prose names the mod's tools |
| docs (GREEN) | `.claude/PROJECT_PROFILE.md:103` (and its prose `:100-102`); `CLAUDE.md` none by name (its prose `:179-181`, `:204`); `docs/INTEGRATION.md` none | 1 | swept; R3 |
| generated copies (GREEN, re-rendered) | `.claude/agents/*.md` (11 files, the `tools:` line), `.claude/settings.json:14,235`, `README.md:339,360` | 15 | `rmx install-hooks --apply`; `scripts/gen-cli-tree.py` |
| tests (RED) | `tests/test_stm.py:326,332`; `tests/test_compaction_handoff.py:80,888` | 4 | renamed by RED |
| scripts, eval (GREEN) | `scripts/score-injection-blocks.py:393` (history reader); `eval/hook_cost/harness.py:48` | 2 | both prefixes; swept |
| records (none) | `workflow/` 58 lines in 27 files (plans and specs, briefs, ch-bsd reports, ledgers, measurements, summaries, one handoff); `eval/mod_probe/` 7 lines in 3 files (probe records and a log) | 65 | not swept: they record what was true |
| memories (the lead's) | no file names `mcp__refmatrix__`; two feedback memories name the MCP server as the model's surface (`feedback_mcp_server_reload_and_orphans`, `feedback_mcp_first_agent_stm`); 35 history files (save-states, impressions, project records) name it in passing | 0 | the lead amends the two (R3) |
| user level (none) | `~/.claude/agents/`, `~/.claude/settings.json`, `~/.claude/CLAUDE.md`: none | 0 | none |

{#rev-census-table}

### What the re-probe rows could change {#rev-reprobe}

- **Row N7** (a deferred mod tool named in an agent's `tools:`): yes in all three loops →
  R1 passes as written. No in any → R1's negative; by q1's recommendation the seven read tools
  the agents name are registered eager (`deferred=False` for those verbs in `verbs.py`,
  `modgen --write`), and N7 is re-run. {#rp-n7}
- **AC-4's spawn** (a packaged agent on GREEN's commit): a no after N7's yes means the sweep
  named a tool wrong; R7's positive guard (q4) is meant to have caught it first. {#rp-ac4}

### The user's answers (L501, 2026-12-06) {#rev-answers}

Q234, asked one by one: q1, q3, q4, q5 and q6 as recommended. q2 was first answered "hold 24.8
for the wake" (L501); **the user then reversed it (L502, Q235): 24.8 is not held.** Claude Code
sessions lose `claude/channel` pushes at the merge, the bus stays readable through
`mcp__rmx__bus_read`, and the wake stays in POP row 7's mod work, reaching sessions when it is
built. q3 moves out of 24.8: `use_observations.bucket` learns `mcp__rmx__` as a change right
after 24.6 merges. {#rev-answers-body}

**Row N7 is answered yes** (batch 7, [[mod-probe-batch7-results#results]]): a deferred mod tool
named in an agent's `tools:` list reaches a foreground subagent, a background subagent and a
teammate with no search step, so R1 (e) holds and q1's eager fallback is not built. {#rev-n7-answer}

### Questions (one line each) {#rev-questions}

- **q1 (R1 (e), N7):** if a deferred mod tool named in an agent's `tools:` is not offered to it,
  register the seven read tools the agents name eager (recommended: what `rmx mcp` gives a
  subagent today; about 9.4 KB of schema in every main-loop request, which the lead measures),
  or stop the task for the user's decision as R1 says? {#q1}
- **q2 (d3):** accept that Claude Code sessions lose `claude/channel` bus pushes at this merge
  (recommended, if the lead finds no session on this machine that receives them: the bus stays
  readable through `mcp__rmx__bus_read`, and the wake is the mod work's, Q137), or hold 24.8
  for the wake? {#q2}
- **q3 (R7, `bucket`):** teach `use_observations.bucket` the `mcp__rmx__` prefix as a change
  right after 24.6 merges (recommended: 24.6 writes those names from its deploy, and until
  then U1's `mode` counts mod reads as `other`), or in 24.8 as written here? {#q3}
- **q4 (R7's guard):** also require every `mcp__` tool a rendered agent names to be a mod tool
  (recommended: R7's own reason is a silent loss, which an absent old prefix does not rule out),
  or absence only, as first written? {#q4}
- **q5 (R2):** after `.mcp.json` goes, no Claude Code session here runs dev-tree verb code (the
  mod reaches the deploy daemon): accept it (recommended: the suites and the lanes test dev code,
  and the MCP test files hold the other-clients path), or keep a dev MCP server under another
  name in an uncommitted local config? {#q5}
- **q6 (R2):** a consumer project's `refmatrix` entry in its own `.mcp.json`: the lead removes it
  at that project's install window from a checklist line (recommended), or `rmx install-hooks
  --check` reports any `.mcp.json` server that runs `rmx mcp`? {#q6}

{#rev-questions-list}

### The lead's rulings on RED's issues (2026-12-06) {#red-rulings}

red-248's notes (`task-24.8-red-notes.md` `#issues`, RED tests `b2b5b183`: 9 seen failing, two
pins with planted cases) raised eight items. All are accepted as RED wrote them: (1) the three
`tests/test_stm.py` sites 24.6 added are renamed with row 12; (2) row 3 also reads `mcp.py`'s
docstring and wants "other than Claude Code" in the help (R3's text); (3) GREEN's rewrite of
`CLAUDE.md` `#mcp-servers` says no `.mcp.json` carries, holds, runs, starts or configures a
server outside `#other-mcp-clients`; (4) row 2 reads the filesystem (L501 q5: no local dev MCP
config); (5) row 7 names both focus entries; (6) row 12 is a rename, recorded as one at the
merge; (7) `bucket` keeps both prefixes (fix-bucket); (8) the MCP files, the hook-sync and the
generated-docs tests run in the release's full suite. GREEN starts after 24.7 merges (shared
files: README, `docs/ARCHITECTURE.md`, the compiled instructions), and 24.8 merges only after
the deploy of 24.5-24.7 shows a mod row in `rmx mod status` (rev row 6). {#red-rulings-body}

### The RED list {#red-list}

rel: depends-on -> [[task-24.7-distribution#red-list]]

Each AC's tests, the file under `tests/`, and the E line each fails with at `7d84ab0b`. RED's
base is master after 24.7 merges; nothing 24.6 or 24.7 builds touches these sites (24.6 holds the
matcher, its row 29), so the lines are predicted from today's master and RED records the exact
text. R4's walk and R7's guards are each one parametrized test whose planted cases pass at HEAD
(the plant is caught). AC-1, AC-4's spawn and row N7 are the lead's probe records, not tests.
{#red-list-lead}

| # | AC | test | E line at HEAD (predicted) |
|---|---|---|---|
| 1 | AC-2, R4 | `tests/test_hooks.py::test_no_claude_code_caller_of_rmx_mcp[install-sh]` | `AssertionError: install.sh:89 names .mcp.json` |
| 2 | AC-2, R2, R4 | `tests/test_hooks.py::test_no_claude_code_caller_of_rmx_mcp[repo-root]` | `AssertionError: .mcp.json at the repo root (install.sh copies the root into a new project)` |
| 3 | R3, R4 | `tests/test_hooks.py::test_no_claude_code_caller_of_rmx_mcp[mcp-help]` (`python -m refmatrix.cli mcp --help`) | `AssertionError: rmx mcp --help tells Claude Code to configure it: 'Configure in Claude Code as an MCP server'` |
| 4 | AC-3, R3, R4 | `tests/test_hooks.py::test_no_claude_code_caller_of_rmx_mcp[docs]` (`CLAUDE.md`, `README.md`, `docs/INTEGRATION.md`) | `AssertionError: no #other-mcp-clients section in docs/INTEGRATION.md` |
| 5 | R4 | `tests/test_hooks.py::test_no_claude_code_caller_of_rmx_mcp[render, templates]` | none: both pass at HEAD; pins, each with its planted case |
| 6 | AC-4, R7 | `tests/test_hooks.py::test_no_template_unit_or_hook_entry_names_the_old_tool_prefix[templates]` | `AssertionError: src/refmatrix/templates/agents/ch-alignment.md:11 names mcp__refmatrix__` |
| 7 | AC-4, R7 | `tests/test_hooks.py::test_no_template_unit_or_hook_entry_names_the_old_tool_prefix[render]` | `AssertionError: the PostToolUse focus entry's matcher names mcp__refmatrix__.*` |
| 8 | AC-4, R7, q4 | `tests/test_composition.py::test_every_mcp_tool_an_agent_names_is_a_mod_tool` (each rostered agent's render; a planted `mcp__rmx__nope`) | `AssertionError: ch-alignment names mcp__refmatrix__rmx_context, not mcp__rmx__<a model verb>` |
| 9 | AC-4, R7 | `tests/test_stm.py::test_capture_records_spawns_textless[mcp__rmx__context]` (RED renames the case and `_SPAWN_BUCKET`'s key) | `AssertionError: D2c: no generated focus capture entry matches mcp__rmx__context (pre=0, post=0)` |
| 10 | AC-4, R7 (`bucket`) | `tests/test_use_observations.py::test_mode_counts_a_mod_read_tool_as_search[mcp__rmx__context-search, mcp__rmx__bus_pub-other]` (the ring event written by `rmx verb run rmx_focus_observe`, the mod's path, then a scan-prompt row) | `AssertionError: D2b: mcp__rmx__context counted in other, not search` (the `bus_pub` case passes at HEAD) |
| 11 | AC-3, R3 | `tests/test_hooks.py::test_briefing_names_the_mcp_tool_first` (moved: the mod's `mcp__rmx__focus_note` first, the Bash form after) | `AssertionError: the briefing does not name the mod tool mcp__rmx__focus_note` |
| 12 | R7 | `tests/test_compaction_handoff.py` `DENY_TOOLS` (`:80`) and `TEAMMATE_TOOLS` (`:888`) renamed to `mcp__rmx__context` | none: a rename; the read gate matches every tool |

{#red-table}

Guards, green at HEAD by design (not REDs), that go red while GREEN works until it re-renders:
`tests/test_repo_hooks_in_sync.py::test_installed_hooks_match_generated` (`.claude/settings.json`),
`tests/test_docs_generated.py::test_hooks_table_section_equals_its_render` (README) and
`::test_cli_tree_section_equals_its_render` (`docs/ARCHITECTURE.md`, after `mcp_cmd`'s help
changes), and `rmx install-hooks --check` (`.claude/agents/`, `.claude/commands/`). AC-2's MCP
test files (`tests/test_mcp_*.py`, `tests/test_phase8_mcp_sched.py`) stay green untouched. {#red-guards}
