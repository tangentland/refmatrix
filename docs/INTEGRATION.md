---
gmd: "0.1"
id: refmatrix/INTEGRATION
title: "refmatrix — Integration Guide"
tags: [integration, hooks, gmd, daemon, watcher]
---

# refmatrix — Integration Guide {#root}

rel: related-to -> [[SYSTEM]]
rel: related-to -> [[ARCHITECTURE]]

This document covers every place refmatrix touches something outside itself:
external CLIs it shells out to, hooks it installs into git and Claude Code,
file formats it consumes (tldr cache, GMD, ADR markdown), the daemon socket
protocol, and the file watcher.

## External tool dependencies {#external-tool-dependencies}

| Tool       | Required? | Used for                                              | Source                          |
|------------|-----------|-------------------------------------------------------|---------------------------------|
| `git`      | Optional  | `rmx sync --since <ref>`, git post-* hooks            | `sync.py:82-84`, `hooks.py`     |
| `rg`       | Optional  | `rmx grep` fallback (preferred over grep)             | `cli.py:931-941`                |
| `grep`     | Fallback  | `rmx grep` when rg unavailable                        | `cli.py:931-941`                |
| `llm-tldr` | Optional  | `rmx tldr-warm` → semantic + call-graph extraction    | `cli.py:1401-1427`              |

Python deps (`pyproject.toml`):

| Package      | Why                                              | Required group   |
|--------------|--------------------------------------------------|------------------|
| `pyroaring`  | `BitMap64` storage for linkage fragments         | core             |
| `click`      | CLI framework                                    | core             |
| `rich`       | Terminal tables / progress                       | core             |
| `duckdb`     | Native catalog backend (phase 3)                 | core             |
| `pyarrow`    | DuckDB interop                                   | core             |
| `llm-tldr`   | Subprocess shim for `rmx tldr-warm`              | optional `[tldr]`|
| `watchdog`   | Filesystem observer for `rmx watch` / daemon     | optional `[watch]`|

Install with optional groups: `pip install -e '.[tldr,watch,dev]'`.

## Composing with `llm-tldr` {#composing-with-llm-tldr}

`llm-tldr` is the per-function extractor; refmatrix is the cross-entity
indexer and query layer. Integration is one-way: refmatrix reads tldr's
on-disk cache. tldr is not aware of refmatrix.

### Cache surface refmatrix consumes {#cache-surface-refmatrix-consumes}

| File                                         | Used as                                | Reader                                  |
|----------------------------------------------|----------------------------------------|-----------------------------------------|
| `.tldr/cache/semantic/metadata.json`         | Richest: per-unit signature, docstring, code preview, CFG/DFG summary, unit_type, language | `ingest.py:_ingest_tldr_metadata` |
| `.tldr/cache/call_graph.json`                | Leaner: `(from_file, from_func) → [callees]`                          | `ingest.py:_ingest_tldr`               |

### Source priority (`ingest.py:40-48`) {#source-priority-ingest-py-40-48}

```
metadata.json  ↘
                → ingest_path() picks first available
call_graph.json  →
                ↗
filesystem      → fallback (tree walk, file-level only)
```

Force a specific source: `rmx ingest . --source metadata|tldr|tree`.

`--source` picks where CODE structure comes from. Markdown is not a code source: every
markdown file the ignore rules keep goes to the GMD pass (`ingest.py:_ingest_markdown_gmd`,
anchors and `rel:` edges) on every `rmx ingest` / `rmx reingest`, whatever the source and
whether or not a tldr cache answered (bug-241). A failed GMD pass is an `Error:` and a non-zero
exit, not a log line. A markdown file whose frontmatter `id:` or `title:` is a list, or that is
not UTF-8, is refused per file (task 31.1): the rest of the batch is GMD-parsed, then `rmx
ingest` and `rmx sync` print one `Error:` line naming the file and exit 1; on the sync route the
refused file keeps its previous rows and is refused again on every sync until it is fixed. `rmx
ingest` takes a directory; a single file is refused with a pointer to `rmx sync -f <file>`
(bug-240).

### Subprocess invocation {#subprocess-invocation}

| Command          | Invokes                                                |
|------------------|--------------------------------------------------------|
| `rmx tldr-warm`  | `tldr warm <path> [--lang <lang>]` then `ingest_path(..., source="tldr")` |

`tldr-warm` is the recommended onboarding command for an unindexed project:
it warms the cache, then ingests in one shot. After that, the sync layer
keeps things current incrementally.

### How refmatrix extends what tldr provides {#how-refmatrix-extends-what-tldr-provides}

| Layer                       | Provided by tldr                          | Added by refmatrix                                  |
|-----------------------------|-------------------------------------------|-----------------------------------------------------|
| Per-function extraction     | ✓ signatures, docstrings, CFG/DFG         | (consumed verbatim into `entities.meta` blob)       |
| Call graph                  | ✓ `(caller, callee)` pairs                | Indexed as `calls` / `called_by` linkage bitmaps    |
| Import analysis             | partial (some langs)                      | Python AST imports (`_ingest_python_semantics`)     |
| Docstring keyword indexing  | ✗                                         | `mentions` linkages from docstring tokens           |
| Markdown semantics          | ✗                                         | H1/H3 PascalCase + fenced class specs → `defines`   |
| ADR-aware extraction        | ✗                                         | ADR class specs, ADR-NNNN xrefs → `defines`, `related_to` |
| Plan/spec/issue extraction  | ✗                                         | `specifies` linkages from `PLAN|ISSUE|SPEC|ROADMAP` files and `plans/`, `specs/`, `issues/`, `roadmap/` dirs |
| Graph Markdown (GMD)        | ✗                                         | Full GMD spec parser: `rel:` typed edges, frontmatter, `{#id}` anchors, `[[wikilinks]]` |
| Pseudocode parsing          | ✗                                         | `.pseudo` file type/func extraction (`is_a`, `defines`) |
| Cross-codebase canon links  | ✗                                         | Per-partition concept → canonical concept           |

## Claude Code integration {#claude-code-integration}

### Hook events installed {#hook-events-installed}

`rmx install-hooks` writes the rmx hook block into the committed `.claude/settings.json`
(project scope; the per-machine `.claude/settings.local.json` keeps only the `env` block) or
prints a snippet for `~/.claude/settings.json` (`--scope user`). The block is GENERATED: the
generator flags are recorded in `.claude/rmx-hooks.json`, and `rmx install-hooks --check`
re-renders and diffs the installed file (exit 1 on drift). A hook that exists only in a settings
file is a template bug — promote it into `hooks.py` or delete it (constitution X).

| Hook event                          | Matcher (tools)                          | Command                                  | Purpose                                       |
|-------------------------------------|------------------------------------------|------------------------------------------|-----------------------------------------------|
| `PostToolUse`                       | `Edit\|Write\|MultiEdit\|NotebookEdit`   | `rmx sync --enqueue-only`                | Append touched paths in the project to `dirty.queue`; others are refused and recorded (bug-677) |
| `Stop`                              | (all)                                    | `rmx sync --flush-queue` (async)         | Drain queue when conversation ends            |
| `SubagentStop`                      | (all)                                    | `rmx sync --flush-queue` (async)         | Drain queue when subagent ends                |
| `SessionStart`                      | `startup\|resume`                        | `rmx sync --flush-queue` + `rmx primer`  | Flush + regenerate `PRIMER.md`                |
| `SessionStart`                      | `startup\|resume\|clear\|compact`        | prints `.refmatrix/PRIMER.md` (no `rmx`) | With the `primer_context` flag: the primer reaches the session here, cut at 9,000 B, never through a CLAUDE.md import (bug-740) |
| `UserPromptSubmit`                  | (all)                                    | `rmx scan-prompt --timeout 5`            | Inject context bundles for mentioned symbols  |
| `PreCompact`                        | (all)                                    | `rmx save-state --precompact --no-sync --timeout N` | Save state + promote, then print the one-line summary instruction |
| `SessionStart`                      | `compact\|clear`                         | `rmx recall-state --handoff`             | Write the full handoff file, inject a pointer |
| `PreToolUse`                        | (all, MCP included)                      | `rmx handoff gate`                       | Deny other tools until the handoff is Read    |
| `PostToolUse`                       | `Read`                                   | `rmx handoff pulled`                     | A Read of the handoff lifts the gate          |
| `UserPromptSubmit`                  | (all)                                    | `rmx handoff remind`                     | Re-say the pointer until the handoff is Read  |

The full generated list is the README hooks table (`scripts/gen-cli-tree.py`).

### Agent run limits {#agent-run-limits}

The generated PreToolUse dispatcher (`rmx rules fire --event PreToolUse`, rendered whenever the
recorded `instructions` option lists PreToolUse, with `agent_id` in its prefilter) counts each
subagent's tool calls and active minutes in `<store>/agents/limits/<agent_id>.jsonl`, and at a
limit denies every tool but `SendMessage` until the lead writes a `limits:` line below
`## Amendments` in the agent's brief (the class
default of its launch row, then the brief's first `limits:` line; the lead session is never
limited; `<store>/agents/limits.off` is the lead's off switch). A failure of the step allows the
call and is counted in `hook_failures.jsonl`. `scripts/utilization.py snapshot` shows the agents
near or at a limit and `watch` exits on a new stop. L403; `src/refmatrix/agent_limits.py`.
There is no `lane_runs` or `commits` limit (L610 cut 2, 2026-12-08): the watch's slot and run
lines are the check on lane load. A brief's `lane_runs=` or `commits=` key is accepted and
ignored, and the agent is told so once; each call's commit and lane start are still counted in
its row, as the flow report's measures. An agent gets at most 4 rounds (L612, 2026-12-08): its
rounds are 1 (the dispatch) plus each column-0 `- **A<n>` entry below `## Amendments`, outside a
code fence (a `Raise`, `Ruling` or `Correction` entry is no round). At a 5th round every tool but
`SendMessage` is denied with one reason line (report what is done and stop; the lead gives new
work to a fresh agent from the brief), a `rounds` stop row is written, and no `limits:` line
lifts it; the snapshot's limit line shows `rounds r/4`.

Every dispatch states its limits (bug-467, L416). The main session's `Agent` call whose prompt
names a brief (the first `workflow/agents/<x>.md`, the launch row's rule) that has no column-0
`limits:` line outside a code fence is denied, the reason naming the brief and the line to add
(`limits: tool_calls=N active_min=N`); a brief that cannot be read is denied
too, and a prompt that names no brief passes (the class defaults apply). `limits.off` turns the
hold off. The sidecar's PreToolUse line carries `agent_id` and `workflow/agents/` beside the
units' literals, so the lead's brief-naming call reaches the step.

rel: implements -> [[task-1m-agent-run-limits#decisions]]

### Hook writes enqueue and return {#hook-writes-queue}

The Stop hook's `rmx focus summarize --promote --timeout 8` and the save-state promote never
wait out a busy writer (task-hook-writes-queue, L212, bug-309: 72 of 136 Stop promotes timed out
on a held writer). One probe classifies the daemon:

- **up**: one `memory_add` dial, bounded by what is left of the budget minus 1 s;
- **busy**, or the dial times out: the digest, with the session's active subject, is written to
  `<store>/hook_writes.spool/` as one durable file. The hook prints `queued: <name>` and
  `daemon busy: queued <name> for the next drain; it is applied when the writer frees`, and
  exits 0. `rmx save-state` prints the same note in place of `promoted … (id=…)`. PreCompact
  prints the note on stderr and does not count it as a deferred commit (L215): the write is
  durable. Only an enqueue that FAILS is a deferred commit there;
- **absent**: the Stop hook refuses (exit 1, nothing queued); save-state writes in-process as
  before. A spool that cannot take the entry exits 1 naming the path and the OS error.

The daemon drains the spool on its flush tick (`RMX_DAEMON_FLUSH_S`, 30 s) and once at boot.
Entries for one memory coalesce by authoring time, and `Store.add_memory(updated_at=)` skips
a write older than the stored row, so a timed-out dial that lands later and its queued entry
write once. An unreadable entry moves to `hook_writes.spool/bad/`. `rmx daemon status` prints a
`hook_writes:` line when entries are pending or bad; the health surface carries
`hook_writes_pending` and `hook_writes_bad`.

rel: implements -> [[task-hook-writes-queue]]

### Compaction and /clear as a handoff {#compaction-handoff}

Compaction behaves like save-state → `/clear` → recall-state (task-compaction-as-handoff, L195;
the user, 2026-11-14). No hook can suppress the compaction summary or trigger `/clear`, so:

- **PreCompact** runs `rmx save-state --precompact --timeout N`
  (`hooks.PRECOMPACT_SAVE_TIMEOUT_S`; the entry's Claude Code `timeout` sits above it). The
  session and transcript come from the hook envelope. The save goes in a fixed order: the
  `savestate_*.md` file and MEMORY.md go to disk first, then the store commit (the STM digest
  promote, a daemon write), the lint and the subject filing, within what is left of N. A commit
  that overruns is said on stderr as deferred; the file stays the durable record, and the
  daemon applies the queued write when the writer frees. Only then does stdout carry the
  instruction: at most one summary line naming the task, the handoff is authoritative, do not
  restate files, decisions or plans. It names the save-state and the handoff file. A failed
  save prints its cause on stderr, exits 0 and names the last good save-state. A manual
  `/compact <text>` saves and prints nothing. With `precompact_checkpoint` off the entry is
  `rmx handoff precompact` (no save).
- **The memory bridge at PreCompact** (task 1k D1/D2, L396 (3)): after the save, the same
  command starts the bridge (`ingest-gmd --as-memory` over the memory dir) as a detached daemon
  job, through the one start `ingest-gmd --detach` uses, with what is left of N (2 s at
  least). The bridge takes 14-93 s, so it finishes after compaction. A refused start (no
  daemon, a busy one past the budget, an ingest already active) leaves the instruction as it
  is, says one stderr line naming the bridge and its cause, writes a `precompact_bridge` row
  to the handoffs ledger, and exits 1 after the instruction; the generated wrapper
  (`hooks._counted`, hook `precompact-bridge`, kind `handoff`) counts it in
  `hook_failures.jsonl` and exits 0. The next post-compaction pointer names the cause in one
  line. `rmx save-state --precompact --no-sync` skips the bridge.
- **The early save-state nudge** (task 1k D3-D6, L393, L396 (1)): `rmx handoff nudge` on
  PostToolUse (no matcher) and UserPromptSubmit reads the newest main-chain usage row of the
  session's transcript (input + cache creation + cache read; `<synthetic>` and sidechain rows
  skipped). W comes from a table (`handoff.CONTEXT_WINDOWS`; any `[1m]` model is 1M). With
  `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` set, T = floor(0.85 x pct/100 x (W - 20,000)); without it,
  T = floor(0.85 x W). At or over T it says ONE line (at most 512 B, channel
  `compaction_nudge`, JSON `additionalContext`): run /save-state now, no commit, no deploy
  (the save-state command's "Triggered run" paragraph). `.refmatrix/handoffs/<session>.point`
  records the rule used and `.nudged` the crossing; the lead's PreCompact removes both. A bash
  fast path answers most calls with no Python start. An unknown model is `nudge-off`: no line,
  one counted row per session. A garbage transcript, or a missing one after the session's
  first read (`.point` written): no line, one counted row. Missing before it is no rows yet
  (a fresh session's first prompt comes before Claude Code writes the file, bug-599).
- **SessionStart `compact|clear|resume`** runs `rmx recall-state --handoff --max-bytes N
  --focus-top 15`: the WHOLE report (a full one measured 45,870 B, over the ~10 KB hook cap)
  goes to `.refmatrix/handoffs/<session>.txt` and only a pointer is injected (path, bytes,
  "read it before any other action; it is the authoritative state", the source rule, a refused
  bridge's cause, the active goal). `resume` arms the read gate as compact and clear do (L396
  (2)). If the file cannot be written, a line says so and the budgeted inline report follows.
  The file (task 1k D8-D10, L395) is a plain `rmx recall-state` for the session, in blocks:
  1 the head with the source rule (continue after compaction; report and wait after a clear or
  a resume) and `ListAgents`; 2 the goal (the save-state's `/goal`, then the status file's
  `{#active-goal}` block verbatim, cut at 8,000 B, with its restore command); 3 the agents, each
  with its clone's commits since the trunk, dirty count, `branch@tip` or last message, and a
  class (LIVE, DONE, PARTIAL, NOT-STARTED; 2 s per git call, 10 s for the block, 7,000 B); 4
  git; 5 the daemon and hub with their versions against the hook's own (`restart pending` when
  behind); 6 the memory bridge's newest as-memory job and the memory files modified after it;
  7 anomalies; 8 the save-state excerpt; 9 the session-start memory pack (the startup entry's
  own command, folded in: that entry now fires on `startup` only), then the recent memory
  files; 10 the focus context (1,500 B; the resume `rmx focus context` entry is gone); 11 the
  STM digest. A leg that fails is one cause line in its block. Over 40,000 B whole blocks are
  cut from the end, the cut stated; blocks 1-5 are never cut. The pointer keeps 9,000 B.
- **The read gate**:
  - Until that file is Read (from its start), `rmx handoff gate` denies every other tool call
    of the session. The deny is JSON `permissionDecision: deny` at exit 0. The wrapper never
    passes exit 2 through, so a broken or older `rmx` allows the call, loudly.
  - `rmx handoff remind` re-says the pointer on every prompt.
  - `rmx handoff pulled` lifts the gate on the Read.
  - The gate never traps a session. A missing, unreadable or day-old file stands it down in one
    line, and so does a `handoffs/` dir it cannot write.
  - A bash fast path keeps the per-call cost at zero Python starts when nothing is pending.
    `REFMATRIX_ROOT` pins the command to the store the shell tested.
- **Subagents and teammates**: their hook input carries the lead's `session_id` plus
  `agent_id`. The handoff, the gate and the pull are the main thread's. A subagent's call is
  never denied, and its Read lifts nothing. Its compaction writes no handoff and arms nothing,
  and its PreCompact saves nothing and prints nothing, so Claude Code's own summary stands.
- **Reaping**: each handoff write reaps unread gates past their expiry, handoff files older
  than 7 days and their ledger rows (`RMX_HANDOFF_NOW` is the clock knob for tests).
- **The active goal** (R6): save-state reads the newest uncleared `/goal <text>` from the
  transcript into its `{#active-goal}` block; recall-state and the pointer carry
  `active goal: /goal <text>` with the instruction to re-issue it if a bare `/goal` shows none.
- **Agents in flight** (Q141, L367): `rmx handoff agent --event launch` (PostToolUse matcher
  `Agent`) appends one row per launch to `.refmatrix/agents/launches.jsonl`: parent session and
  transcript, tool_use_id, name, description, subagent type, agent id, status, the agent's
  transcript path, and the first `workflow/agents/<x>.md` and `/Volumes/littlebig/<dir>` its
  prompt names. The prompt itself is never stored. `--event stop` (SubagentStop) appends the
  stop row. Neither prints anything; each carries a 10 s Claude Code `timeout`. A failure is
  one `hook_failures.jsonl` row of kind `agents`, said at the next SessionStart as
  `rmx handoff agent: N agent-ledger failure(s) ...`: the SessionStart report entry
  (`rmx rules fire --event SessionStart`) renders whenever any rendered command counts its
  failures, so with the `instructions` option on or off (bsd-0900 B1). recall-state's
  `## Agents in flight` covers, across sessions, every background launch with no stop row and
  every teammate (a teammate stays for the ledger's 7 days). A teammate's stop row does not
  close it: a teammate can be resumed by SendMessage. It shows `idle since <stop>` unless its
  transcript moved on after the stop. Each row shows its transcript and last activity:
  `waiting on <tool> since <ts>` when the transcript ends in a call with no result (a running
  call, or one held on a permission ask). The `waiting` ones come first, then the rest newest
  first; at most 12 are listed (`agent_ledger.AGENTS_MAX`), and a line counts the rest
  (bsd-0900 S1). Below them come the save-state's transcript-parse lines for agents the ledger
  has no launch row for. The section stays under `handoff.AGENTS_SECTION_MAX_BYTES`; over it,
  the parse lines are cut first, then launches from the end of that order. Rows are kept 7
  days (`RMX_AGENTS_NOW` is the clock knob for tests).
- **Telemetry**: `rmx telemetry --context` reports `handoff` (written, pulls with path, bytes and
  seconds to the Read, stand-downs, reaps, PreCompact bridge starts) from
  `.refmatrix/handoffs/ledger.jsonl`.

rel: specified-by -> [[task-compaction-as-handoff]]
rel: specified-by -> [[task-1k-compaction-save-state]]

### Briefing doc {#briefing-doc}

`rmx install-hooks` also writes `.refmatrix/CLAUDE.md` — a briefing for
agents working in the project. It's not overwritten by default; suggested
usage is to add `@.refmatrix/CLAUDE.md` to the project's top-level
`CLAUDE.md`.

### `scan-prompt` — agent context injection {#scan-prompt-agent-context-injection}

When the `UserPromptSubmit` hook fires, `rmx scan-prompt` tokenizes the
prompt, matches symbol-shape tokens against indexed concepts, fuses
top hits via RRF, and emits a token-budgeted context bundle. The bundle
is injected as additional context for the model on that turn.

### The mod's tools {#claude-code-mod}

Claude Code reaches rmx through the plugin `rmx` (`mod/`, installed or loaded from the deploy
tree by `rmx mod enable`; the install line is in the README, "The Claude Code plugin (`rmx`)").
There is no `rmx mcp` server on this path and no `.mcp.json`: the mod registers the model verbs
as tools named `mcp__rmx__<verb>` (the verb's name without `rmx_`: `rmx_context` is
`mcp__rmx__context`), deferred, so the main loop finds them with `ToolSearch` and a subagent is
offered the ones its `tools:` list names. They are served over the local daemon's HTTP socket,
so a deploy needs no `/mcp` reconnect and leaves no per-client process behind. The generated
hooks capture calls with the matcher `mcp__rmx__.*`, and the packaged agents list
`mcp__rmx__context`, `query`, `search`, `memory_recall`, `graph`, `locate` and `where`.
`rmx mod status` shows the mod's build and the copy each recent session used. The design is
[[refmatrix/adr-0008-two-tier-verb-host]]; `CLAUDE.md` `#mcp-servers` has the workstation's
wiring.

**Without the mod, agents get no rmx tool** (0930-B1, L525). Only a session that loaded the mod
serves `mcp__rmx__*`: one started before `rmx mod enable`, a project without the plugin, or a
session whose mod failed to load serves none, and an agent it dispatches starts with no rmx tool.
There is no fallback server (`.mcp.json` is gone). The generated PreToolUse `Agent` entry
(`rmx handoff agent --event check`) warns at dispatch when the agent's definition lists an
`mcp__rmx__` tool and the mod's `RMX_MOD_LIVE` marker is unset or stale; it never blocks the
call. `rmx mod status` shows which sessions run the mod: restart one without it. Until then the
agent looks things up with `scripts/rmx-master <verb>` (read verbs, this repo's wrapper).

rel: related-to -> [[refmatrix/adr-0008-two-tier-verb-host]]

### The bus wake {#bus-wake}

A bus message addressed to a session reaches it without a poll (task-6d). Addresses are
channels: `session:<sid>` is a session's main loop and `session:<sid>:agent:<agentId>` one of its
agents. A message also comes back to the loop that published its parent (`reply_to`), and the
`wake_channels` patterns (plugin option, default `proj:{store}:*`, `''` for none) reach the main
loop with new messages only: a session gets no backlog from before its first wait. A pattern
never matches a `session:` channel, and a `session:` pattern is refused. A loop never gets its
own messages back (the hub reads `origin_session` / `origin_agent`, which `rmx_bus_pub` fills
from the caller; the CLI's and the hub's own publishes carry none). {#bus-wake-addresses}

The mod long-polls the hub with `rmx_bus_wait` (`loops="session"`, `consume=false`, at most
20 s, on the hub's `hub-wait` lane, `RMX_HUB_WAIT_WORKERS`, default 16; a full lane answers 503
at once). The hub renders one text per recipient: at most 10 messages and 8,000 B (the
`bus_wake` budget), each body cut at 2,000 B with a line naming `rmx_bus_history`, every
header field a publisher chose printed with its control characters replaced and cut at 120 B
(bug-605), and a header saying the text is bus data, not the user's words. The mod starts a
turn with `$.prompt.submit` only while no main-loop turn runs (a mail that arrives during a turn is sent at
its end, after a fresh wait), and sends an agent's mail with `$.session.send({ to: { agentId } })`;
a send that is refused or not delivered goes into the main loop's prompt, naming the agent. It
acks a delivery on its next wait only once the delivery resolved, so a failed one comes again. At
most one wake per 30 s and 20 per hour: past that mail is held, not acked, with one toast and
`wake: N held` on the status line. A failed wait or delivery is one transcript line per distinct
error and a `wake` note on the status line until a success clears it; the wake backs off 5 s on a
busy hub and 30 s on an absent one. `bus_wake: off` turns it off. After `/clear` the old session
id keeps receiving (up to 8 ids). {#bus-wake-mod}

A model or an agent can wait in its own turn: `mcp__rmx__bus_wait` (default `consume=true`
returns its own loop's mail). The CLI twin is `rmx bus wait <patterns…> --agent <key>
--timeout-s N [--json]`. `bus_read` keeps its own per-name cursor; the wake's cursors are per
recipient loop and channel, so mail one consumes the other does not see again. `session:`
messages are reaped after `RMX_HUB_BUS_RETENTION_DAYS` (3) with `global:queues`; a subscriber
whose in-process queue is full is counted (`dropped` in `rmx bus stats`, one `hub.log` line per
episode), and the wake re-reads the bus, so it loses nothing to it. {#bus-wake-model}

rel: implements -> [[task-6d-bus-wake#decisions]]

## Other MCP clients {#other-mcp-clients}

`rmx mcp` stays for every MCP client other than Claude Code (task 24.8, d1). It is a
dependency-free JSON-RPC server over stdio, a thin adapter over the same verbs (`mcp.py`
builds its tools from the model verbs, and the parity gate holds the two surfaces together), and
it bridges the hub bus to `claude/channel` pushes for clients that take them. Add it to the
client's server list; for a client that reads a JSON server list:

```json
{
  "mcpServers": {
    "refmatrix": {
      "command": "rmx",
      "args": ["mcp"]
    }
  }
}
```

Its tools are named `rmx_<verb>` (`rmx_context`, `rmx_memory_recall`, ...). The server is a
per-client process: after a deploy the client reconnects to load new tools. Claude Code does not
use it; see [[#claude-code-mod]].

## Git integration {#git-integration}

### Hooks installed (`hooks.GIT_HOOK_SCRIPTS`) {#hooks-installed}

`rmx install-hooks --apply` writes these into `.git/hooks/` from `hooks.GIT_HOOK_SCRIPTS`
(`--force` replaces an existing hook).

| Hook              | Command                                                         | Trigger                                 |
|-------------------|-----------------------------------------------------------------|-----------------------------------------|
| `post-commit`     | `rmx sync --since HEAD~1` (a root commit: the empty tree)       | Every commit                            |
| `post-merge`      | `rmx sync --since ORIG_HEAD`                                    | After merge                             |
| `post-checkout`   | `rmx sync --since $1..$2` (only when `$3 == 1`, `$1` not null)  | Branch switch (not file checkout)       |
| `post-rewrite`    | `rmx sync --since <oldest pre-rewrite OID>`                     | After rebase / amend                    |

### The store gate {#store-gate}

Each hook syncs only in a checkout that has its own store that a sync may write. The gate is
`hooks._store_gate`. It is built from `store.WRITER_CATALOG_FILES` and `daemon.SOCKET_NAME`,
never retyped:

- **A daemon socket** `.refmatrix/rmxd.sock` passes. Git cannot track a socket, and a live
  daemon takes the write.
- **Otherwise a writer catalog must be present and NOT tracked by git**:
  `catalog.A.duckdb`, `catalog.B.duckdb`, `catalog.duckdb` or `catalog.db`, for which
  `git ls-files` prints nothing. A dir holding only the legacy `catalog.db` passes the gate,
  and the `rmx sync` it runs is refused with one line naming the file (task S1,
  [[ARCHITECTURE#backend-selection-backend-py]]): the hook reports it as a failed sync.
  - A checkout with no catalog exits 0 silently. That covers a worktree or clone that has only
    a tracked `.refmatrix/CLAUDE.md`.
  - A checkout whose catalog git tracks also exits 0 silently, whether it is the main
    checkout, a worktree or a clone. It has no daemon, and a sync would write the committed
    binary (bug-212 r1). To keep such a repo fresh, untrack the catalog
    (`git rm --cached .refmatrix/catalog*` and ignore it) or run its daemon.
  - If `git ls-files` itself fails, the hook prints
    `refmatrix: <hook>: git ls-files failed; not syncing` and does not sync.

`post-checkout` also exits 0 on an initial checkout (`git clone`, `git worktree add`). There
the previous HEAD `$1` is the null sha, and the checkout is not a branch switch.

### Failures are loud, and never fail git {#hook-failures}

Every hook backgrounds and disowns `rmx sync`, so the git operation never waits on it and
never fails because of it.

- The sync's stdout is discarded. Its stderr stays on the terminal that ran git.
- A non-zero exit adds `refmatrix: <hook> rmx sync FAILED (exit N); its error is above`.
- Both lines can print after the shell prompt returns.

### No command opens a tracked catalog read-write in-process {#sync-tracked-catalog}

When no daemon answers, a writer opens the catalog read-write in its own process. Every CLI,
verb and MCP site that opens or replaces a writer catalog (`catalog.A.duckdb`,
`catalog.B.duckdb`, `catalog.duckdb`, `catalog.db`) in-process first calls ONE store-level
check, `store.refuse_tracked_catalog_open` (bug-212 r2-r5, rulings L72, L82 and L95):

- `cli._store_rw()`, through the CLI's one wrapper `cli._refuse_tracked_catalog_open`. It
  serves `rmx sync` (`--files`, `--since`, `--flush-queue`, `-i`), `rmx ingest`,
  `rmx memory add`, `rmx ingest-gmd --as-memory` (the memory bridge), `rmx tldr-warm`, and the
  daemon-down repair commands.
- The same wrapper, called directly by `rmx compact`, which opens the file without a
  `Store`. It checks before it pings or stops the daemon, so a tracked catalog never costs the
  daemon it names as the remedy. (`rmx migrate-to-duckdb`, the second such command, went with
  the SQLite backend in task S1, 2026-11-19.)
- `verbs.local_write` serves every no-daemon verb write (`rmx add concept|entity`,
  `rmx protect`, `rmx noise`, ...). It also serves `rmx init`, `rmx partition drop`,
  `rmx focus change-subject`, the MCP `rmx_memory_add` fallback and the save-state promote,
  which used to open the store themselves.

The daemon is the exception. Its own writer, its A/B slot merge and repair, and the hub's
global store are not checked: a write through the daemon is the remedy the refusal names.
An AST census test keys on the guarded resource, not on one constructor. It fails when
`src/` adds any of these outside the checked sites and a short allowlist with reasons:

- a read-write `Store(`, under any alias;
- a non-`:memory:` `open_duckdb` / `duckdb.connect`;
- a rename or unlink onto a writer-catalog path;
- a copy (`shutil.copy*`, `write_bytes`) whose destination is a writer-catalog path.

`rmx init` and `rmx partition drop` take the in-process route only when the daemon is ABSENT.
A daemon that is alive but not answering is busy, not absent, and they refuse with one
`Error: daemon busy ...` line.

Before the catalog opens, the check asks git (`store.git_tracked_catalogs`) and refuses if a
writer catalog is tracked:

- one `Error: refusing to open <full path of the catalog> read-write in-process: git tracks
  this store's catalog (...)` line that names both remedies (untrack it with
  `git rm --cached`, or start the daemon). MCP replies `isError` with the same text;
- a non-zero exit, with the catalog bytes unchanged.

In `rmx save-state` and MCP `rmx_save_state` the handoff file is written first, and the
refusal arrives through a later step:

- If the STM promote or the memory bridge is refused, or fails for any reason, the verb raises
  one error: `save-state wrote <target> but its promote failed: ...` (or `its memory bridge
  failed: ...`, or both).
- The CLI prints what was written, runs `--commit`, then prints that line on stderr and exits
  1. MCP replies `isError`, and the reply body is the full result (`target`, `promoted`,
  `sync`, ...) with that `error` added.
- A bridge that is only DEFERRED is not a failure. This happens when another ingest job still
  holds the single-active-ingest slot at the end of the wait (`RMX_BRIDGE_WAIT_S`, 120 s).
  - The result carries `sync.deferred = {job, reason}` and no `sync.error`.
  - The CLI prints `warning: memory bridge deferred: ingest job <id> still running ...` on
    stderr and exits 0.
  - MCP replies normally.
  - The next save-state or SessionStart bridges the dir.

A refused `rmx focus change-subject` leaves the session's STM subject as it was. The store
row is written before the STM subject is switched, and the line ends `the session's subject
is unchanged (still '<old>')`.

The check runs two bounded git subprocesses (`rev-parse`, `ls-files`) before every
in-process open, about 25 ms on a small idle repository (measured 2026-11-13) and roughly
30-100 ms on a large or busy one; a write through the daemon pays nothing.

A read can reach the same opener. `_read_store()` serves reads from a reader file, in this
order: `catalog.read.duckdb`, then `read_only.duckdb`, then, when an `active` marker names a
slot, the INACTIVE slot only; without a marker, the legacy `catalog.duckdb`. Only when that
file is missing and no daemon runs does a read fall to `_store_rw()`. On a tracked store it
gets the same refusal. The line is worded as an open, and its tail claims no write. A tracked
store that has a reader file is served read-only and not refused.

A socket file that a crashed daemon left behind passes the hook gate, and this refusal is what
then stops the write. With a live daemon nothing opens in-process, so nothing is refused, and
the daemon writes the catalog itself. A store with no `.git` at or above it, or one whose
catalog git ignores, is still written in-process. When the answer is unknown, the open is
refused too, because unknown counts as tracked. The line then reads `refusing to open <path>
read-write in-process: cannot tell whether git tracks the catalog under <store>: ...`. That
happens when:

- `git ls-files` fails;
- `git rev-parse` fails while a `.git` exists at or above the store (a corrupt `HEAD`);
- either call runs past 10 s (`git <call> timed out after 10s`).

`rmx sync --since <ref>` bounds its `git diff` the same way: past 10 s it fails with
`Error: sync --since <ref> failed: git diff timed out after 10s in <project>`, never a silent
hang in the backgrounded hook.

### A vanished working directory {#vanished-cwd}

A backgrounded hook can outlive `git worktree remove`. Every cwd read (`cli`, `discovery`,
`sync`, `mcp`, `cctree`) goes through `workdir.current_dir()`. When the directory is gone it
raises `workdir.WorkingDirectoryGone`, never a raw `FileNotFoundError`:

- The CLI prints one `Error: the working directory no longer exists (<$PWD>); ...` line and
  exits 1. The conversion happens in `cli._RmxGroup`, for every command.
- The remedy in that line depends on context. With `REFMATRIX_ROOT` set, the command still
  needed the cwd (for example to resolve the partition), so the line says to cd to an existing
  directory.
- `rmx mcp` answers the tool call with `isError` and the same text, and keeps serving.
- `rmx version` still works, and its telemetry row carries `cwd: null` and `cwd_error`.

### `rmx sync --since <ref>` {#rmx-sync-since-ref}

`rmx sync --since` calls `git diff --name-only <ref>` to get the list of changed files, then
re-ingests only those paths. A file whose mtime equals `tracked_files.mtime` is skipped
(`sync._sync_one`).

If git rejects the ref, `sync.GitRefError` is raised and the CLI prints one line:
`Error: sync --since <ref> failed: git diff exited N: <git's message>`. The daemon route and
the daemon-down enqueue route print the same text.

## GMD (Graph Markdown) integration {#gmd-graph-markdown-integration}

GMD is a spec for markdown documents that carry typed relations and stable
addressability — designed to replace plain markdown in `CLAUDE.md`, `SKILL.md`,
memory files, notes. Spec lives at `../gmd/SPEC.md`.

### What refmatrix's GMD ingestor (`ingest_gmd.py`) accepts {#what-refmatrix-s-gmd-ingestor-ingest-gmd-py-accepts}

| Input syntax                                  | Becomes                                                       |
|-----------------------------------------------|---------------------------------------------------------------|
| `gmd:` frontmatter                            | doc-level entity (`kind=doc`)                                 |
| `{#id}` block anchor                          | concept entity (with `/` allowed for hierarchy — spec §3)     |
| `rel: <verb> -> <target>`                     | linkage edge (auto-creates verb type if not registered)       |
| `rel: <verb> -> <target> {weight=0.8}`        | weighted linkage                                              |
| Heading hierarchy (CommonMark)                | `part-of` linkages on direct parents                          |
| `[[#section-id]]`                             | intra-doc reference                                           |
| `[[doc-id#section-id]]`                       | cross-doc reference                                           |
| `[[ref]]` outside `rel:` lines                | `mentions` linkage on resolved target                         |
| Frontmatter `imports: [a, b]`                 | `imports` linkage on doc-level entity                         |
| Frontmatter `id:`, `title:`, `tags:`, `alias` | entity attributes                                             |

### Verb policy {#verb-policy}

- Spec §8 recommends an open vocabulary: `supports`, `contradicts`,
  `derives-from`, `supersedes`, `depends-on`, `instance-of`, `part-of`,
  `mentions`, `defines`, `example-of`.
- Authors MAY use any kebab-case verb. refmatrix auto-creates the linkage
  type on first encounter (`daemon.py:_op_add_linkage_type` /
  `ingest_gmd.py:_ensure_linkage`).
- Pre-registered verbs (with inverses) live in `store.py:DEFAULT_LINKAGES`.

### Recent extensions {#recent-extensions}

- `_ID_RE` now allows `/` in IDs (`ingest_gmd.py:30`), matching spec §3's
  `[a-z0-9][a-z0-9._/-]*` so hierarchical IDs like `project/foo` parse.
- `specifies` + `specified_by` registered in `DEFAULT_LINKAGES` so author
  GMD `rel: specifies -> [[#X]]` and rmx's plan-doc heuristic produce the
  same edge type.

## File watcher integration {#file-watcher-integration}

### Backend {#backend}

[watchdog](https://github.com/gorakhargosh/watchdog) (optional dep, install
with `pip install -e '.[watch]'`).

### Behavior (`watch.py`) {#behavior-watch-py}

| Concern              | Value                                                                |
|----------------------|----------------------------------------------------------------------|
| Root                 | `project_root` (recursive)                                           |
| Events monitored     | `on_created`, `on_modified`, `on_deleted`, `on_moved`                |
| Relevant extensions  | `CODE_EXTS ∪ DOC_EXTS` (`watch.SUPPORTED_EXTS`)                      |
| Ignored paths        | whatever `ingest.should_ignore(p, root)` excludes — see [[#ignore-rules]] |
| Debounce             | Configurable window (default 500ms); coalesces bursts into one batch |
| Handler              | Calls `sync_files(paths, semantic=True)` on the coalesced batch      |

### Ignore rules (`.refmatrix_ignore`) {#ignore-rules}

Every walker — the `rmx ingest` tree walk, both watchers (`watch.is_relevant`), `sync`
(including its purge of a path that became ignored) and the `rmx ingest-gmd` doc walk — asks
ONE predicate, `ingest.should_ignore(p, root)`; `ingest.ignore_reason` says why. The
per-project file is `<project>/.refmatrix/.refmatrix_ignore`, one line each, `#` comments:

| Line                 | Meaning                                                                    |
|----------------------|----------------------------------------------------------------------------|
| `name`               | a path SEGMENT anywhere (`workflow`, `.claude`)                            |
| `*.glob`             | fnmatch on the file name (`*.log`)                                         |
| `a/b`                | anchored to the project root: that path and everything under it           |
| `!path`              | RE-INCLUDE: anchored to the project root, a glob allowed; files only       |

Precedence, first match wins (bug-216 R1 + R11):

1. `INGEST_IGNORE_DIRS` (`node_modules`, `venv`, `__pycache__`, `dist`, `build`) — always
   ignored; nothing re-includes them. One list: the watcher keeps none of its own (R12).
2. A `!path` line — included, whatever ignore line matches and wherever it sits.
3. An ignore line — ignored.
4. The BUILT-IN include: `CLAUDE.md` at the project root and `.claude/PROJECT_PROFILE.md`, when
   the file carries GMD frontmatter, are included with no ignore file at all (a fresh clone, CI).
5. The built-in hidden-directory rule — any segment starting with `.` is ignored.

So `.claude` + `!.claude/PROJECT_PROFILE.md` ingests the profile and nothing else under
`.claude/`; a `CLAUDE.md` line keeps excluding CLAUDE.md (the fleet's files carry one until it
is removed) and `!CLAUDE.md` beats it. A `!dir` line re-includes NOTHING — list each file — and
is reported once on stderr when the spec loads. `scripts/check-gmd-parity.py`, run by
`scripts/lint-gmd.sh`, fails when a GMD doc in the lint scope is excluded by these rules, naming
the file and the rule (R3).

**Which root a path is judged against.** The spec is read from, and the segment rules (1 and 5)
apply BELOW, the PROJECT root — never the ingest target (bug-216 R2-base + remedy B1):

- `rmx ingest <dir>` and MCP `rmx_ingest`: ALWAYS the project the store belongs to (the parent
  of its `.refmatrix/`). A `<dir>` inside it is judged by that project's spec, segment rules below
  the root: `rmx ingest <proj>/.claude[/projects/x/memory]` stores nothing but a built-in-included
  GMD `.claude/PROJECT_PROFILE.md`. A `<dir>` OUTSIDE it is judged on its absolute path, as
  before bug-216: a memdir under any `.claude/` stores nothing, and no other store's ignore file
  is ever read for it (remedy B1-r2). The store's OWN ignore file still applies to an outside
  file, but by FILE NAME only (an outside path has no project-relative path): a bare-name or
  glob line (`*.log`, `NOTES.md`) matches it, an anchored line (`docs/private`) and a `!path`
  re-include never do (remedy r3 M3). Memories go through `ingest-gmd --as-memory`, never as
  `kind=doc`.
- the watcher and `sync`: the watch root / project root, so a project under `<x>/.hidden/` or
  `<x>/build/` syncs, while a `build/` INSIDE the project stays out.
- `rmx ingest-gmd <dir>`: the spec from the project root (the nearest `.refmatrix/` above
  `<dir>`); the segment rules below `<dir>` itself — a directory handed in explicitly is taken as
  given (`rmx session ingest` indexes cards under `.refmatrix/sessions/` this way). Every path it
  excluded is named in its report, prestage's included.

A deleted file at a built-in-include path stays in scope, so its delete event reaches `sync`,
which purges it.

**Changing the ignore file on a live store.** An edit to `.refmatrix_ignore` is not a file event
the daemon acts on, and docs ingested before the edit are not re-judged. Re-including a doc that
others already cite (R4: the rule docs) is: back up the file, edit it, then run `rmx reingest
--force --no-sessions` through the daemon. The forced pass clears the mtime stamps AND the GMD
content hashes, so every citer is re-processed and its pending `rel:` lines bind; a plain `rmx
ingest .` skips a citer whose GMD content hash still matches. Then measure with
`scripts/check-rel-landing.py` on a copy of the catalog.

rel: specified-by -> [[task-bug216-rule-docs-in-graph#r1]]
rel: specified-by -> [[task-bug216-rule-docs-in-graph#r4]]
rel: specified-by -> [[task-bug216-rule-docs-in-graph#r11]]
rel: specified-by -> [[task-bug216-rule-docs-in-graph#r12]]

### Embedded vs standalone {#embedded-vs-standalone}

- **Standalone**: `rmx watch` runs the observer in the foreground (good for
  debugging).
- **Embedded**: `rmx daemon start` runs the same observer on a worker thread
  inside the daemon (`daemon.py:_start_watcher`). This is the production
  path — single process owns the catalog lock AND the watcher.

## Daemon socket protocol {#daemon-socket-protocol}

The daemon listens on `.refmatrix/rmxd.sock` (Unix socket). Protocol is
**newline-delimited JSON** — one JSON object per line, request and response.

### Wire format {#wire-format}

```json
// request
{"op": "query", "args": {"expr": "defines:parser", "limit": 50}}

// response (success)
{"ok": true, "result": {"rows": [...], "cardinality": 42}}

// response (error)
{"ok": false, "error": "unknown linkage: foobar"}
```

### Client API (`daemon.py:72-99`) {#client-api-daemon-py-72-99}

```python
from refmatrix.daemon import ping, call

if ping(project_root):                           # health check
    result = call(project_root, "query", expr="defines:auth")
else:
    # fall back to opening Store directly
    ...
```

### Op inventory {#op-inventory}

See [[ARCHITECTURE#daemon-concurrency-layer]] for the full op table.

### Concurrency model {#concurrency-model}

The daemon is single-threaded for catalog ops (Store is not thread-safe).
The watcher runs on a worker thread but routes through the same socket to
the main thread so all Store access is serialized. `flush_queue_async`
breaks this rule deliberately: it returns immediately to the client and
processes the queue on a background thread. Acceptable because (a) the
client doesn't need the result and (b) the only writer is still the
daemon's main loop, just shifted in time.

## CLI surface (top-level) {#cli-surface-top-level}

```
rmx
├── init                       create .refmatrix/ in cwd
├── info                       print store metadata
├── daemon start|stop|status   per-store daemon lifecycle
├── partition list|add         multi-codebase shared catalog
├── canon link|siblings        cross-partition canonicalization
├── add entity|concept|linkage-type
├── list entities|linkages|queries
├── link / unlink
├── query                      DSL set algebra
├── neighbors                  walk linkages
├── context                    token-budgeted bundle (--since <ref> also)
├── co-occur                   co-mention analysis
├── describe                   every stored fact about ONE entity (row+edges+vectors)
├── grep                       index-backed + rg/grep fallback + learn-on-miss
├── top                        top-N concepts by density
├── save-query / run
├── stats / telemetry
├── ingest                     --source metadata|tldr|tree --semantic
├── tldr-warm                  shell out to llm-tldr, then ingest
├── ingest-gmd                 GMD-specific ingest
├── sync                       --files / --since / --flush-queue / --enqueue-only / --invalidate
├── queue                      list pending dirty.queue
├── watch                      foreground filesystem watcher
├── primer                     density-ranked PRIMER.md
├── scan-prompt                UserPromptSubmit hook target
├── install-hooks              install git + Claude Code hooks
├── compact                    DuckDB EXPORT / IMPORT to reclaim space
├── checkpoint                 DuckDB WAL flush + index rebuild
├── vacuum                     drop zero-linkage concepts + stale tracked_files
├── prune-noise                mark/drop concepts by DF thresholds
├── export / import            JSON dump / restore
└── dump-log / rebuild         rebuild bitmaps from append-only log
```

## Onboarding checklist for a new project {#onboarding-checklist-for-a-new-project}

```bash
cd my-project
git init                              # if not already
pip install llm-tldr                   # optional but recommended
pip install '<refmatrix-path>[tldr,watch]'

rmx init                              # creates .refmatrix/
rmx daemon start                      # owns the catalog + embeds watcher
rmx tldr-warm . --semantic            # llm-tldr + ingest in one shot
rmx install-hooks                     # git + Claude Code hooks
rmx primer                            # prints the primer (typed edges); --out writes a file
rmx query "defines:<your_main_concept>"
```

From this point on, edits trigger incremental sync automatically via either
the file watcher (running in the daemon) or the Claude Code `PostToolUse`
hook. No manual `rmx ingest` needed unless you import data from outside the
project tree.
