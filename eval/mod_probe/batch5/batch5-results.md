---
gmd: "0.1"
id: mod-probe-batch5-results
title: "Plan-24 mod probes, batch 5 (2026-12-05): 24.6's re-probe rows 5, 6, 7, 20 and the proposed N1, N2 on Claude Code 2.1.337"
tags: [eval, probe, mod, plan-24]
metadata:
  node_type: measurement
  created: 2026-12-05
---

# Plan-24 mod probes, batch 5 (2026-12-05) {#root}

rel: evidence-for -> [[plan-24-mod-transport#reprobe]]
rel: evidence-for -> [[task-24.6-context-and-observation#rev-reprobe]]
rel: derives-from -> [[mod-probe-batch4-results]]

Claude Code 2.1.337, the lead, for 24.6 ([[task-24.6-context-and-observation#rev-reprobe]]).
`mods/rp9` hooks `prompt.submit` (adds a `context` entry; a 60,000-character one when the prompt
says `rp9-big`), `tool.check` (answers `ask` for a Bash command holding `rp9-askme`), `tool.call`
(logs `$.session.cwd()`; adds `context: [...]` to an `echo rp9-ctx` result), `agent.spawn`, and
sets `RP9_MARK` by `$.env.set` at `session.start` and every 5 s. The scratch project's settings
hooks (`mods/settings-hook.sh` on UserPromptSubmit, PreToolUse, PostToolUse, Stop, SubagentStop,
SubagentStart) log the marker and the envelope's `cwd` and `agent_id`. Run 1 headless (`-p`); run
2 interactive in `tmux` (default mode, then auto mode), with a background subagent, a named
teammate, a fork and a foreground subagent. Logs under `logs/` are the interactive run's, whole
(ids and paths only). {#method}

| row | fact | result | evidence |
|---|---|---|---|
| 5 | `tool.check` fires for background, fork and teammate loops, interactively | **yes, all three**, with their `agentId` (`adbd…` background, `a07b…` fork, `amate5-…` teammate) | `interactive-rp9.log` 07:49:52-07:49:54 |
| 6 | `tool.check` can answer `ask`, honoured in default and auto mode | **yes, both:** a permission prompt "Hook tool.check requires confirmation for this command: RP9-ASK: … [plugin:rp9]" in default mode and again in auto mode | the session's screen; `tool.check ASK` rows |
| 7 | context beside an allowed call | **yes:** `tool.call`'s result with `context: string[]` (the 2.1.337 type; batch 3 sent a string) reached the model (it quoted TERN, under `-p`) | run 1 |
| 20 | `$.env.set`'s marker reaches the settings hooks | **yes for UserPromptSubmit, PreToolUse, PostToolUse, Stop, SubagentStop and SubagentStart**, headless and interactive, the timer's refresh included (SessionStart: no, batch 3) | `interactive-settings-hook.log` |
| N1 | what a `prompt.submit` hook adds that the model reads, and a cap | **`next({ ...e, context: [...] })`**: each entry reached the model, `-p` and interactive (PLOVER every turn); a 60,000-character entry reached it whole (SNIPE, `-p`): no cap up to 60 KB | run 1; the interactive screen |
| N2 | a loop's own cwd | **the session's:** `$.session.cwd()` in a subagent's `tool.call` hook and the settings envelope's `cwd` both gave the project dir; a Bash `cd` does not carry between a subagent's shell calls, so an agent working in a clone names it in each command (`cd <clone> && git …`), on both transports alike. q6 (a) holds | `interactive-rp9.log` (agent `a6399…`), `interactive-settings-hook.log` |

{#results}
