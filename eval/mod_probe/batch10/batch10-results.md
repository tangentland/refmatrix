---
gmd: "0.1"
id: mod-probe-batch10-results
title: "Plan-24 mod probes, batch 10 (2026-12-06): task-6d's R2, a timer's $.session.send({ to: { agentId } }) starts a turn in an idle background agent, on Claude Code 2.1.337"
tags: [eval, probe, mod, bus, wake]
metadata:
  node_type: measurement
  created: 2026-12-06
---

# Plan-24 mod probes, batch 10 (2026-12-06) {#root}

rel: evidence-for -> [[task-6d-bus-wake#gates]]
rel: derives-from -> [[mod-probe-batch9-results]]

Claude Code 2.1.337, the lead, for task-6d's R2 gate (L529, Q254). `mods/rp12` keeps the first
agent spawned (its `agentId` from `agent.spawn`'s result), and 15 s after that agent's first
turn completes (the agent then idle) a timer calls `$.session.send({ to: { agentId }, text })`.
It logs `agent.spawn`, `turn.start` / `turn.complete` with their `agentId`, `session.receive`
and the send's result, nothing the model wrote. One run, interactive in `tmux`, a scratch
project, the mod by `--plugin-dir`, `--setting-sources project`, a clean environment (`env -i`),
model Haiku 5.5; the prompt had the main loop spawn one background agent named `t1`
(`general-purpose`, "answer T1-READY") and stop. {#method}

| row | fact | result | evidence |
|---|---|---|---|
| R2 | a timer's `$.session.send({ to: { agentId } })` to an idle background agent | **yes: it starts the agent's turn.** The send resolved `{"isDelivered": true}` and a `turn.start` with that `agentId` came 17 ms after the call; the agent answered, and its answer reached the main loop as an agent message, which started a main-loop turn | `logs/interactive-rp12.log` 07:33:39-43 |
| spawn ids | what `agent.spawn` returns for a named background agent | `agentId` set, `teammateId` undefined: `to: { agentId }` is the address | `logs/interactive-rp12.log` 07:33:22 |

{#results}

**Caveat.** The agent was a named background agent spawned by the main loop (`run_in_background`
with a `name`), the shape rmx's leads dispatch; a teammate of an agent team was not run. The
`session.receive` hook did not fire for the send (no line), so a mod cannot count deliveries
there; the send's own result is the record. {#caveat}

**What it means for task-6d.** R2 holds: GREEN may merge AC-11's `session.send` path, with the
lead-session fallback kept for a send that resolves `isDelivered: false`. An agent's answer to a
wake reaches the lead's main loop as an agent message and starts a main-loop turn there; the
wake's rate bound (D8) does not count those turns, which the engine starts, not the mod.
{#meaning}
