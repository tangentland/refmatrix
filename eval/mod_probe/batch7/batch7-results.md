---
gmd: "0.1"
id: mod-probe-batch7-results
title: "Plan-24 mod probes, batch 7 (2026-12-06): 24.8's row N7, a deferred mod tool named in an agent's tools list, on Claude Code 2.1.337"
tags: [eval, probe, mod, plan-24]
metadata:
  node_type: measurement
  created: 2026-12-06
---

# Plan-24 mod probes, batch 7 (2026-12-06) {#root}

rel: evidence-for -> [[plan-24-mod-transport#reprobe]]
rel: evidence-for -> [[task-24.8-retire-mcp-and-retarget#rev-answers]]
rel: derives-from -> [[mod-probe-batch6-results]]

Claude Code 2.1.337, the lead, for 24.8 R1 (e) (proposed by arch-248 as row N7). `mods/rp10`
registers two tools at `session.start`: `ping` with `isDeferred: true` and `pong` with
`isDeferred: false`, answers both, and logs each `agent.spawn` and `tool.call` with its
`agentId`. Two project agents (`mods/agents/*.agent.txt`, run as `.claude/agents/<name>.md`) list `tools: Bash, mcp__rp10__ping` and `tools:
Bash, mcp__rp10__pong`: no ToolSearch, so a tool not offered cannot be found. Run 1 headless
(`-p`, foreground subagents); run 2 interactive in `tmux`, a background subagent and a named
teammate. Both under the lead's login in a scratch project, the mod by `--plugin-dir`, no
settings edited. {#method}

| row | fact | result | evidence |
|---|---|---|---|
| N7 | a deferred mod tool named in an agent's `tools:` list is offered to that agent, with no search step | **yes, in every loop:** a foreground subagent under `-p` (1.2 s after its spawn), a background subagent and a teammate interactively (1.4 s and 1.2 s), each called `mcp__rp10__ping` once; the eager `pong` the same (foreground) | `logs/headless-rp10.log`, `logs/interactive-rp10.log` |

{#results}

The probe mod read the call's argument from the wrong field (`word=undefined` in every line);
the call itself and its `agentId` are what the row asks. {#caveat}

**What it means for 24.8.** R1 (e) holds with 24.5's deferred registration, so L501 q1's
fallback (seven eager tools, about 9.4 KB a request) is not needed. The control against `rmx
mcp` was not re-run: agents naming `mcp__refmatrix__` tools were offered them on 2026-11-14
(`PROJECT_PROFILE.md` `#corpus`, L85). {#meaning}
