---
gmd: "0.1"
id: mod-probe-batch3-results
title: "Plan-24 mod probes, batch 3 (2026-11-29): the re-probe on Claude Code 2.1.332, headless"
tags: [eval, probe, mod, plan-24]
metadata:
  node_type: measurement
  created: 2026-11-29
---

# Plan-24 mod probes, batch 3 (2026-11-29) {#root}

rel: evidence-for -> [[plan-24-mod-transport#reprobe]]
rel: derives-from -> [[mod-probe-batch2-results]]

Claude Code 2.1.332, `claude -p --model haiku --setting-sources project --strict-mcp-config
--plugin-dir rp2 [--plugin-dir rp3]`, each run in an empty scratch directory, with
`--allowedTools "Bash(echo:*)" Agent Task Skill ToolSearch mcp__rp2__rp2_ping`. No store, no
settings file of this machine read or written (run 5 reads the scratch project's own
`.claude/settings.json`; run 6 reads the scratch project's own skills and agent). Six runs by
plan-24-rev for the plan-24 freshness revision and its amendment to L361.
Headless only: every row marked interactive in [[plan-24-mod-transport#reprobe]] is still to
probe. {#method}

- `mods/rp2`: the probe mod (a tool, a skill, a command, an agent, hooks on 14 events) as run 3
  and run 4 used it. Run 2 used the same hooks with a wider deny match (the whole event JSON), so
  its deny also caught the Agent call whose prompt held the marker.
  The plugin's agent, command and skill files are committed as `*.md.txt` so the GMD gate does
  not read them as documents; drop the `.txt` to run the mod.
- `mods/rp3`: four event names kept apart so a rejected name could not stop `rp2` loading.
- `mods/rp5` and `mods/rp5-project/` (run 5): a mod that sets `RMX_MOD_PROBE` at
  `session.start` and logs `agentId` and `tool_use_id`, with the scratch project's settings
  hooks (`hook.sh` on SessionStart, PreToolUse and SubagentStart) that log the envelope's ids
  and the variable (`settings.json` was the project's `.claude/settings.json`).
- `mods/rp6` and `mods/rp6-project/` (run 6): a mod that registers an agent with
  `$.agent.register` (its prompt is a core text plus an overlay file read from the project with
  `$.fs.read`, its `skills:` names a bare project skill) and appends a project overlay file to a
  plugin skill at `skill.prompt`; the scratch project held a skill with the plugin skill's bare
  name, a second skill, an agent preloading the plugin skill, and the two overlay files
  (`rp6-project/` is that project's `.claude/`, each file with `.txt` added).
- `logs/run<N>/probe.log`, `probe3.log`, `settings-hook.log`: the mods' event logs, filtered (the last line of each
  says what was dropped). The model's output is not committed
  ([[eval-mod-probe-readme#excluded]]); the code words below are the probe's own strings.

{#files}

## Results {#results}

| # | fact | result on 2.1.332 | evidence |
|---|---|---|---|
| 1 | the hooks module loads from `--plugin-dir` under `-p` | **yes**, as a worker at tier `user` | debug line `hooks module rp2@inline loaded (worker, environment 1, tier user)` |
| 2 | the loader checks the module's form | **yes, new against batch 2:** run 1 did not load: "`on()` is called with a spread argument; `$` is always spelled `$.noun.event(...)` at the call site, `on` is always `on("<event>", hook)`". Literal `on("…", hook)` calls load | run 1 `run.err` (quoted here; not committed) |
| 3 | `tool.check` fires in the main loop | **yes**, for Bash, ToolSearch, Skill and Agent. Event keys `tool, input, tool_use_id, isReadOnly`; `next(e)` answers `{"decision":"allow","rule":"Bash(echo:*)"}`. It runs inside `tool.call`'s `next` | run 2 and run 3 `tool.check` rows |
| 4 | a `tool.check` deny blocks the call and its reason reaches the model | **yes**: returning `{decision: "deny", reason}` gave the model "Permission to use Bash denied by plugins rp2, cc-plugin-privacy: RP2-DENY-REASON: …"; `tool.call`'s result then has `isError` | run 3 `tool.check DENY agentId=MAIN`; the model quoted SKUA |
| 5 | `tool.check` fires for a subagent's calls, and a deny reaches it | **yes** (a foreground plugin subagent): rows carry `agentId`; the subagent quoted the same refusal | run 3 `tool.check DENY agentId=a611c05b95f2e82e5` |
| 6 | the agent TYPE is on `tool.check` / `tool.call` | **no**: only `agentId`. `agent.spawn` has `subagentType` and its `next` answers `{model, agentId}`; `classic.SessionStart` has `agent_id` and `agent_type` keys | run 3 `agent.spawn … next keys=model,agentId`; `probe3.log` line 1 |
| 7 | context beside an allowed call, with no decision | **not delivered in the two forms tried:** a `context` key added to the `tool.check` verdict, and one added to `tool.call`'s result. The right form is not known without the types | run 3: no TERN, no AVOCET in the model's answer |
| 8 | `skill.prompt` fires for a packaged skill | **yes** (the Skill tool, main loop): keys `skill, text, frontmatter, source, pluginName, path`; a rewrite of `text` reached the model | run 2 `skill.prompt skill=rp2:rp2skill`; the model gave KESTREL and PUFFIN |
| 9 | a plugin command's name, and what fires for it | `/rp2:rp2cmd` (namespaced). `command.run` fires with `command="rp2:rp2cmd"`, then `skill.prompt` with `source=plugin`; the rewrite reached the model | run 4 rows; the model gave MERLIN and PUFFIN |
| 10 | a plugin agent's name | `rp2:rp2agent` in `agent.offer` (`source=plugin`) and as `subagentType` | `probe3.log` `agent.offer`; run 3 `agent.spawn` |
| 11 | an `agent.spawn` rewrite reaches the subagent | **yes** (foreground). The parent does not see the added text and called the subagent's code word unverified | run 3; the subagent reported GANNET |
| 12 | a subagent calls a mod tool named in its `tools:` list | **yes**: `pong agentId=a611c05b95f2e82e5` | run 3 `rp2_ping SERVED agentId=…` |
| 13 | the main loop is offered a mod tool registered `isDeferred: false` | **unclear**: in run 2 the model called ToolSearch first and said the schema was not loaded; `tool.describe`'s row for the tool has no `isDeferred` key | run 2 `tool.call tool=ToolSearch`; `probe3.log` |
| 14 | `turn.start` carries `agentId` for a subagent | **yes, changed against batch 2** (keys `text, turnId, agentId`); `turn.complete` carries it too | run 3 `turn.start agentId=a611…` |
| 15 | events under `-p` | fire: `session.start`, `classic.SessionStart` (`source=startup`), `prompt.context`, `prompt.section`, `prompt.compose`, `prompt.submit`, `turn.start`, `turn.complete`, `tool.call`, `tool.check`, `tool.describe`, `agent.offer`, `agent.spawn`, `session.measure`, `session.end` (`reason=other`) | all four logs |
| 16 | `session.measure` | fires after a tool step and at turn end: keys `context{tokens, window, percent}, rateLimits, cost, changed` | `probe3.log` (values dropped) |
| 17 | `tool.describe` | fires once per tool at session start (28 rows), the mod's own tool included: keys `tool, description, provider[, isDeferred][, mcpServer]` | `probe3.log` |
| 18 | `turn.complete` | keys `answer, durationMs, isAborted, turnId, reason, usage[, agentId]`; `next` answers `text, usage, by`. Whether it can hold a stop was not tried | run 3 |
| 19 | `claude plugin validate` sees the form rule of row 2 | **yes**: exit 1 on a module with the spread call ("Validation failed", the loader's message), exit 0 on `rp2` | run by hand on both mods |
| 20 | `$.env.set` at `session.start` reaches settings hooks | **PreToolUse and SubagentStart: yes**, in the main loop and in a subagent. **SessionStart: no** (`RMX_MOD_PROBE=unset`): that hook does not see a marker set in `session.start` | run 5 `settings-hook.log` |
| 21 | the mod's `e.agentId` is the hook envelope's `agent_id` | **yes**, the same string (`ac82b5f08e8bb20f9`) in `tool.call` and in the subagent's PreToolUse and SubagentStart envelopes | run 5, both logs |
| 22 | the mod's `tool_use_id` is the hook envelope's | **yes**, for the main loop's and the subagent's calls | run 5, both logs |
| 23 | the hook envelope carries `agent_type` for a subagent's call | **yes** (`rp5:rp5agent` on PreToolUse and SubagentStart); the mod's tool events do not (row 6) | run 5 `settings-hook.log` |
| 24 | a plugin skill and a project skill of the same bare name | **coexist, no shadowing:** `rp6:ovskill` gives the plugin's body, `ovskill` the project's | run 6: the model gave KESTREL for the first and DUNLIN for the second |
| 25 | a plugin skill takes a local overlay | **yes, through the mod:** `skill.prompt` fires for the plugin skill and text the hook appended from a project file reached the model | run 6 `skill.prompt skill=rp6:ovskill … source=plugin`; the model gave KESTREL and WHIMBREL |
| 26 | `skill.prompt` fires for an agent's `skills:` preload | **yes**, at the spawn, with `agentId` absent (the parent's context), for a plugin skill and for a project skill; the overlay reached the subagent | run 6 rows after each `agent.spawn`; `ovagent` gave KESTREL and WHIMBREL |
| 27 | `$.agent.register` exists, and how the agent is named | **yes; namespaced:** `$.agent.register({ name, description, prompt, tools, skills })` answered `{"agent":"rp6:regagent"}`; `agent.offer` lists it with `source=plugin`; the bare name `regagent` is not a type | run 6 `agent.register OK`; the model spawned `rp6:regagent` |
| 28 | a registered agent's `skills:` may name a bare project skill, and its body is preloaded | **yes** | run 6: the registered agent gave CURLEW; `skill.prompt skill=projskill` at its spawn |
| 29 | a registered agent's prompt composed from a core and a project overlay file | **yes:** the mod read the overlay with `$.fs.read` and joined it to the core text; the agent held both | run 6: the registered agent gave IBIS and GODWIT |

## Not run {#not-run}

`session.compact` in a subagent (needs a forced compaction, as P5 of
[[instruction-probes-2026-11-25#verdicts]] ran); `ask` from `tool.check` and anything
interactive; teammates; an installed copy against a `--plugin-dir` copy; `skill.prompt` for a
skill a subagent invokes itself; a registered agent in the background, re-registered after
`session.start`, or with a `tools:` list checked; the fetch re-probe (30 s abort, 101 and 104
byte paths). {#not-run-body}
