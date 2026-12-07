---
gmd: "0.1"
id: agent-brief-arch-6d
title: "Brief: arch-6d (ch-architect, Opus): the one-page spec for POP row 6d, the bus wake (0.93.1, L527)"
tags: [agent-brief, spec, mod, bus]
metadata:
  node_type: brief
  created: 2026-12-06
---

# arch-6d: spec the bus wake {#root}

rel: implements -> [[plan-of-plans#queue]]

You are arch-6d, `ch-architect`. **Kind of work:** a feature's spec (process v2: one page, scaled, with its RED test list; RED and GREEN build it later in separate hands). You write no `src/`, `mod/` or test code. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-6d`, branch `arch-6d`, base master (the dispatch names the sha). No test runs.
- **The task:** POP row 6d (L527, Q250): the mod delivers a bus message into the session or agent it is addressed to, so a lead or agent is interrupted back instead of polling `mcp__rmx__bus_read`: the wake of an idle session and `rmx_bus_wait` (Q137's part of A1 (c)). The pane, mod-registered agents and the rest of row 7 stay out. Row 7a (the agent monitor) stays in row 7, but the wake must be addressable so 7a can push a stall through it.
- **Read:** L527, L502, L501, L361 in `workflow/ledgers/rulings.md`; Q137, Q235, Q250 in `workflow/ledgers/questions.md`; `workflow/plans/plan-24-mod-transport.md` `#mod-work`, `#q-g5`, `#reprobe`; `docs/architecture/explorations/claude-code-mod-transport.md` (the bus row); `/Users/tholley/claude_tools/refmatrix/workflow/review-output/plan-24-probes/batch9/api-excerpt-2.1.337.d.ts.txt` (gitignored: read it from the dev tree; the engine's `$.prompt.submit`, `$.session.send`, `$.clock`); `mod/src/index.ts`, `handshake.ts`, `health.ts`, `route.ts`, `standdown.ts`; the bus in `src/refmatrix/hub.py` and `verbs.py` (`rmx_bus_*`), and the old `claude/channel` bridge in `mcp.py` (what it pushed, how it was addressed: `from`, `reply_to`, project); POP row 7a; the memories `project_claude_channel_push_works`, `project_mcp_bus_passthrough_fix`, `reference_claude_code_mod_probe_facts_2_1_337`, `reference_idle_teammate_not_woken_by_task_notification`.
- **API facts (Claude Code 2.1.337 types):** `$.prompt.submit({ text, asUser?, wait? })` starts a turn of its own once the session is idle (framed "The <plugin> plugin sent a message" unless `asUser`); `wait: false` enters the running turn at its next step (it interrupts no tool call); `$.session.send({ to: { sessionId } | { agentId } | name, text })` is SendMessage's own delivery and wakes an idle teammate; `$.clock.every` / `after`; `$.http` with `socketPath` and `timeoutMs` up to 10 min (a long poll). **R1 is a gate on the lead's probe** (batch 9, running now): does a timer's `$.prompt.submit` wake an idle interactive session, and does `wait: false` enter a running turn; cite it as `[[mod-probe-batch9-results#results]]`.
- **The spec decides, with a recommendation for each open choice:** who receives (session id, agent id, channel subscription; how an agent subscribes), the delivery path (long-poll `rmx_bus_wait` over the HTTP socket vs a `$.clock` poll; which store or the hub serves it), the framing and size cap of the woken prompt, `wait: false` or wait-for-idle, de-dup and mark-read, loops (a woken turn that publishes must not wake itself), failure visibility (G6: never silent), and what replaces `claude/channel` for 7a. Census every bus verb and the mod's timers it touches.
- **Artifact:** `workflow/plans/task-6d-bus-wake.md` (GMD: goal, ACs each with the test that proves it, files, risks answering `self-audit`, the RED list with predicted E lines, open questions one line each with the recommended answer), merged by the lead. Report as text, with a one-page summary.
- **Hard rules:** read-only against every live store; no plugin install or settings edit; no filesystem search from `/`; never export `REFMATRIX_ROOT`; lookups through `scripts/rmx-master` or the read-only `mcp__rmx__*` tools.
- **Orient first:** a memory recall on the bus, `claude/channel` and the wake; context lookups on `Bus`, `rmx_bus_read`, the mod's handshake; a registry search on the bus (Families `memory-session`, `daemon-concurrency`); name what you found.
- **Time box:** 120 active minutes; report when done or blocked.

limits: tool_calls=250 commits=10 lane_runs=1 active_min=120

## Amendments {#amendments}
