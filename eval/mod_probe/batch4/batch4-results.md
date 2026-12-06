---
gmd: "0.1"
id: mod-probe-batch4-results
title: "Plan-24 mod probes, batch 4 (2026-12-05): re-probe rows 17, 21, 30 (headless) and 23, 24 (interactive) on Claude Code 2.1.337"
tags: [eval, probe, mod, plan-24]
metadata:
  node_type: measurement
  created: 2026-12-05
---

# Plan-24 mod probes, batch 4 (2026-12-05) {#root}

rel: evidence-for -> [[plan-24-mod-transport#reprobe]]
rel: evidence-for -> [[task-24.5-mod-core#rev-reprobe]]
rel: derives-from -> [[mod-probe-batch3-results]]

Claude Code 2.1.337, one run by the lead before 24.5 merges (L477, L480):
`claude -p --model haiku --setting-sources project --strict-mcp-config --plugin-dir rp7
--allowedTools "mcp__rp7__rp7_eager,mcp__rp7__rp7_all,ToolSearch"` in an empty scratch
directory, no store, no settings file of this machine read or written. The prompt asked for
`rp7_eager`, then `rp7_all`. `mods/servers.py` served the unix sockets (missing, refused, a
regular file, a reset with linger 0, a hang, working servers at 62, 101 and 103 bytes). The
model's output is not committed ([[eval-mod-probe-readme#excluded]]); `logs/run1/probe.log` is
the mod's own log, whole (it holds no model text), and `servers.log` the servers'. {#method}

- `mods/rp7`: three tools (`rp7_eager` registered `isDeferred: false`, `rp7_lazy` `true`,
  `rp7_all` `false`), a `tool.describe` hook logging the placement in and out, an `http.fetch`
  hook logging the tool list of the engine's first model request (`defer_loading`), and
  `rp7_all`, which runs 13 fetch cases and 8 `$.process.run` cases in sequence.

{#files}

## Results {#results}

| re-probe row | fact | result on 2.1.337 | evidence |
|---|---|---|---|
| 17 | a mod tool registered `isDeferred: false` is offered without ToolSearch | **yes.** `tool.describe` gives no `isDeferred` for `rp7_eager` and `rp7_all` and `true` for `rp7_lazy`; the engine's first request lists `rp7_eager` and `rp7_all` without `defer_loading` and does not list `rp7_lazy`; the model called `rp7_eager` first, with no ToolSearch call. Batch 3's ToolSearch-first was the model's choice, not a deferral | `probe.log` `tool.describe`, `engine.request #1`, the first `tool.call` |
| 21 | the engine's fetch abort and rejection shapes | **30 s abort, unchanged:** `aborted: no complete answer within 30000ms` after 30,006 ms, the server saw the connection closed; `timeoutMs: 2000` aborts at 2,004 ms with `… within 2000ms`. **Strings:** missing, refused unchanged from 2.1.304; a regular file `failed: ENOTSOCK: ENOTSOCK: Was there a typo …`; a reset `failed: ECONNRESET: ECONNRESET: The socket connection was closed unexpectedly. …`. **Changed:** a path of 104 or 124 bytes rejects `failed: ENOENT: ENOENT: …`, not ENAMETOOLONG (2.1.304), so the message no longer tells a too-long path from a missing one ([[#too-long]]). Paths of 101 and 103 bytes dial and answer 200: the engine's limit is the OS's. `timeoutMs` outside 1..600000 (0, 700000) rejects at once: `http.fetch: init.timeoutMs is a whole number of ms, 1 to 600000 (host check)`. Every rejection is `HooksError`, `code` undefined, own keys `message, name, stack, line, column` | `probe.log` `fetch …` rows; `servers.log` |
| 30 | `$.process.run`'s cap, option names and timeout shape | **Options** (the 2.1.337 types): `cwd, env, stdin, timeoutMs, terminal, sandbox`. **Cap:** 30 s when absent (`sleep 40` rejected after 30,050 ms), 600,000 ms at most; 0, -1 and 700000 reject at once: `process.run: init.timeoutMs is a whole number of ms, 1 to 600000 (host check)`. **Timeout shape:** a rejection, `HooksError`: `$.process.run(sleep) aborted: still running after 1500ms` (the child killed). A missing executable rejects `failed to start: ENOENT: no such file or directory, posix_spawn '…'`; a non-zero exit resolves (`exitCode` 3); a signal-ended child resolves `exitCode` 1. The result's keys: `exitCode, stdout, stderr, isStdoutTruncated, isStderrTruncated` | `probe.log` `process …` rows |

{#results-table}

**The too-long finding (row 21).** 24.4 R3's twin classifies ENOENT as `TransportAbsent`,
which licenses the in-process spawn (d5), and ENAMETOOLONG as `TransportUndialable` (never a
spawn). On 2.1.337 an over-long path reads as ENOENT, so the twin alone would spawn for it. The
lead's amendment A1 to 24.5 (2026-12-05, [[task-24.5-mod-core#rev-2026-12-04]] row A1): the mod
refuses before any fetch when the socket path's UTF-8 length is 104 bytes or more (the daemon
never binds one, `httpsock.SUN_PATH_MAX`), so the rule holds without reading the engine's
string. {#too-long}

**Row 30 against L480 (3).** GREEN always passes `timeoutMs`, clamped to 1..600000: the host
check refuses anything outside that range, so the clamp is required, not cosmetic. A timeout is
a rejection naming the elapsed limit, which L480 reads as `TransportBusy` (a write: not
confirmed). {#row-30}

## Run 2: interactive, rows 23 and 24 {#run2}

`claude --model haiku --setting-sources project --strict-mcp-config --plugin-dir rp2
--allowedTools 'mcp__rp2__rp2_ping,Agent,Task,ToolSearch,SendMessage,Bash(echo:*)'` in a `tmux`
session, an empty scratch directory, `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`, auto mode on. The
mod is batch 3's `rp2` ([[mod-probe-batch3-results#files]]) with one line changed: its
`agent.spawn` hook also logs `next`'s `agentId`, the spawn's `name` and `teamName`. Two prompts:
a subagent of type `rp2:rp2agent` calling `mcp__rp2__rp2_ping` (n=23), then the same as a named
teammate `mate24` (n=24). `logs/run2/probe.log` is the mod's log, whole (keys and ids only, no
model text). {#run2-method}

| re-probe row | fact | result on 2.1.337, interactive | evidence |
|---|---|---|---|
| 23 | subagents are offered and call mod tools in an interactive session | **yes.** The engine ran the subagent in the background though the prompt asked for the foreground; it called the mod tool: `rp2_ping SERVED agentId=a69bc49d45f02e616`; `turn.start`, `turn.complete` and `tool.check` (its `SubagentHandback`) carry that `agentId` | `probe.log` 02:34:03-02:34:06 |
| 24 | teammates see mod events and tools at all | **yes.** `agent.spawn` fires for a teammate with an `isTeammate` key, and its `next` answers `{model, agentId, teammateId}` (`agentId=amate24-fb513d82808e8e29`); the teammate's `turn.start` and `turn.complete` carry that id; it was offered the mod tool and called it: `rp2_ping SERVED agentId=amate24-…` | `probe.log` 02:34:37-02:34:41 |

{#run2-table}

So 24.5 R2's agent map (the type from `agent.spawn`, keyed by `next`'s `agentId`) covers
background subagents and teammates too, and the stand-down classes of 24.6 d8 need no "no
mod" case for either. Row 5 (`tool.check` for background and teammate loops) is 24.6's and
is not settled here: the teammate's only call was the mod's own tool, which the mod answers at
`tool.call` before any check. {#run2-reading}
