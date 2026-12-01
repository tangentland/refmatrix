---
gmd: "0.1"
id: task-24.6-context-and-observation
title: "Task 24.6: context and observation move into the engine as a second transport — prompt.submit carries scan and recall, tool.call observes every tool with its result through one tool-event builder, turn.complete replaces the Stop entries, tool.check carries the compiled table, a session log keeps what the ring leaves out; a shell entry stands down by class only where the mod's event is shown to fire"
tags: [task, plan-24, mod, hooks, context, observation, stm, fallback, instructions]
metadata:
  node_type: task
  status: approved
  created: 2026-10-20
  updated: 2026-11-29
---

# Task 24.6: context and observation move in {#root}

> Plan: [[plan-24-mod-transport]]
> Status: Approved by the user 2026-11-30 (L365); open items below are build-time gates. The user's answers are applied (L361: Q132, Q138,
> Q139). Open: re-probe rows 5, 6, 7, 19, 20 and 24 (AC-7); R9's 65,536-byte cap (with `truncated`
> and the full length) and the `call_text` action are accepted (L365; 0 of 5,981 calls over 64 KB in 30 days). Re-specified 2026-11-29
> ([[#cut]]); the r7 text is at master `0044a4e3`.
> Depends on: [[task-24.2a-hook-verbs-explicit-session]] (every verb called here),
> [[task-24.5-mod-core]] (handshake, routing, outbox, the agent map),
> [[task-24.4-generated-mod-surface]] (the generated hook arguments and prefilter).
> Critical path (L357): yes, one ch-bsd pass before the merge.

rel: part-of -> [[plan-24-mod-transport]]
rel: depends-on -> [[task-24.2a-hook-verbs-explicit-session]]
rel: depends-on -> [[task-24.5-mod-core]]
rel: depends-on -> [[task-24.4-generated-mod-surface]]
rel: implements -> [[plan-24-mod-transport#goals]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#split]]
rel: derives-from -> [[plan-24-mod-transport#reprobe]]
rel: derives-from -> [[spec-alignment-2026-11-26-reports#rows-14-16]]
rel: related-to -> [[task-U1-use-observations#d2c]]
rel: related-to -> [[feedback_install_hooks_no_claude_reaps]]
rel: related-to -> [[feedback_no_raw_prompts_in_public_repo]]

## Why {#why}

The hot hooks are where the integration is thinnest: three `UserPromptSubmit` processes race
(the `input` hook writes what `scan-prompt` and `recall` read), and `focus hook --event tool`
re-parses a stdin envelope to learn what a tool did, only for the tools its matcher lists. In
the engine the prompt events are ORDERED, a tool call is seen with its result, for every tool
and loop (G3), and the session is the engine's (G1). Nothing here is a new design (plan D7):
each row calls a verb the shell entry already calls, with the same arguments, budget and
ledger. The shell entries stay generated: a broken or absent mod must not leave a session with
nothing. {#why-lead}

## The event map {#event-map}

"Class" is the stand-down class of [[#r7]]. A row with no class is not moved by plan-24.
{#event-map-lead}

| generated shell entry today (`hooks._claude_hook_block`) | mod form | class |
|---|---|---|
| UserPromptSubmit: `scan-prompt` + `curator status`; `focus hook --event input`; `memory recall --stdin-json --k 12 --scope both --pack` | `prompt.submit`: `rmx_focus_observe(input)` AWAITED, then in parallel `rmx_scan_prompt`, `rmx_memory_recall(trigger="prompt")`, `rmx_curator(status)`; the texts go in `context` entries | `prompt` |
| PreToolUse / PostToolUse on `FOCUS_CAPTURE_MATCHER`: `focus hook --event tool-pre` / `tool`; PostToolUse on edits: `sync --enqueue-only` | `tool.call`, every tool, every loop: observe `tool-pre`, `await next(e)`, observe `tool` with the result, `rmx_sync(enqueue)` for an edit; the result is returned unchanged | `tool` |
| Stop: `sync --flush-queue`, `focus hook --event say`, `focus summarize --promote`; SubagentStop: flush | `turn.complete`: main loop: `rmx_focus_observe(say, text=e.answer)`, `rmx_focus(summarize, promote=True)`, `rmx_sync(flush)`; with `agentId`: `rmx_sync(flush)` | `stop` |
| PreToolUse / PostToolUse dispatcher: `rmx rules fire --event …` behind its shell prefilter | `tool.check` and `tool.call`'s post half: the generated TS prefilter, then `rmx_rules_fire` ([[#r6]]) | `rules`, off until [[#r6]]'s probes read |
| SubagentStart dispatcher (I1.g, window 2) | none: `agent.spawn` cannot key the once-ledger before the agent exists; the mod reads `agent.spawn` only for the agent map (24.5 R2) | — |
| C1's entries (`handoff gate / pulled / remind`, SessionStart `recall-state --handoff`, the PreCompact save or `handoff precompact`) and 10.3's marker entries | none: they stay shell entries (L361, Q139) | — |
| SessionStart: `focus hook --event session-start`, `memory recall --session-start`, `focus context` on resume, `curator status`, the flush, the PRIMER regeneration, the memory bridge (`ingest-gmd --as-memory --detach`), `rules fire --event SessionStart` | none: a `prompt.context` block is shared with every subagent, which would repeat I1.g's block; the PRIMER is `CLAUDE.md`'s import and the bridge is a memory path | — |
| InstructionsLoaded `rules loaded`; a Stop check entry once I1.e's Stop trigger is installed (re-probe row 18); the hand-written `.claude/hooks/*`; the user-global grep hooks; p20-0 | none | — |

## Decisions {#decisions}

| # | decision | reason |
|---|----------|--------|
| d1 | The input observation is awaited BEFORE scan and recall start | they read what it writes (21.1 R9's order); in the shell they race |
| d2 | Arguments and budgets are the generated ones: `--k 12 --scope both --pack`, `--max-tokens 2000`, the timeouts and the recorded flags (`scan_prompt`, `memory_hooks`, `composite_every`, `stop_promote`) come from the ONE table `hooks.py` renders, emitted for the mod by `modgen` (24.4 R1). No `userConfig` field repeats one | the r7 text had `recall_k` 5 against the generated 12; two sources drift |
| d3 | What was delivered is the VERB's knowledge: the composite's sent marker and the `.emitted/` ledger, reset by 10.3's marker. The mod keeps no delivered set in `$.state` and passes no `skip_block_shas` | a second set is never reset at compaction ([[refmatrix/adr-0007-instruction-architecture#once]]) |
| d4 | On the mod path the push is a verb call that says so: with `caller.hook_event = "UserPromptSubmit"`, `rmx_scan_prompt` and `rmx_memory_recall` write 31.5's capture row, apply U1's held-out arm and emit the delivered events exactly as the CLI emitters do (24.2a R4). A verb call with no `hook_event` still writes no capture | 31.5 AC-0-11 pins "a verb call writes no capture"; without this the capture, the held-out arm and `cue` go dark on the mod |
| d5 | ONE ring policy on both transports: Agent, Task, SendMessage and `mcp__*` calls are recorded by tool name only (U1 D2c, L255). The mod also keeps each such call's full text in a session log keyed by `tool_use_id` ([[#r9]]) | the user, L361 (Q138): "I assume the ring holds a reference key that can be used for efficient log lookup/access" |
| d6 | A tool call seen by both transports is recorded once: the observe is idempotent by `tool_use_id` (24.2a R3), which the hook envelope and the mod event both carry, as the same string ([[plan-24-mod-transport#reprobe]] row 25) | the stand-down is then an economy, not what keeps the ring single |
| d7 | Engine writes go to the daemon on every call; a failed observe is an outbox entry (24.5), never a failed tool call; `$.state` holds no STM | 24.5 d7 |
| d8 | The stand-down marker is `$.env.set("RMX_MOD_LIVE", "<epoch s>")` and `RMX_MOD_EVENTS` (the class list), set first in `session.start` and refreshed every 10 s by its own timer; the guard window is 45 s. The generated guard tests `[ -n "$RMX_MOD_LIVE" ]` before it calls `date`, so a session without the mod pays nothing | a dead mod must hand the events back within a minute; the dispatcher's miss path is held to 10 ms ([[refmatrix/adr-0007-instruction-architecture#dispatcher-cost]]) |
| d9 | The guard is a recorded option, `mod_guard` in `.claude/rmx-hooks.json`, written by `rmx install-hooks --apply --mod-guard` on the user's go, as `instructions` is | `--check` re-renders from recorded flags; an install window is user-gated (ADR 0007 `#amend-7`) |
| d10 | A class is guarded only when the mod's event is shown to fire in EVERY loop its shell entry fires in | `$.env` is one value per process; a deny or an observation must not depend on which loop made the call |
| d11 | No new always-on text, no reasoning capture, no rewrite of any row: the `refmatrix:memory` section, the `session.append` capture and the `agent.spawn` brief of r7 are cut | [[#cut]] |

## Requirements {#requirements}

1. **R1, the prompt (d1 to d4).** `prompt.submit`, main loop: observe, then the three verbs in
   parallel, each with `caller.hook_event = "UserPromptSubmit"` and `caller.prompt_id`
   (`<session>:<n>`); then `next({ ...e, context: [...(e.context ?? []), ...texts] })`, empty
   parts omitted. A failed part is one transcript line `[rmx] <part> unavailable: <type>:
   <message>` and the others still arrive. {#r1}
2. **R2, the tool call (d5 to d7).** `tool.call` for every tool, main loop and subagents:
   `tool-pre` awaited before `next`, `tool` after it with `result`, `tool_use_id` and
   `agent_id = e.agentId`. The shell matcher (`FOCUS_CAPTURE_MATCHER`: ten tool names and
   `mcp__refmatrix__*`) covers part of what the mod covers, so the deploy is a regime mark for
   every count read off the ring (U1's `mode`, 31.5). A call the permission check refused
   comes back from `next` with `isError` ([[plan-24-mod-transport#reprobe]] row 4) and is
   recorded as a `tool` event holding the refusal; what the shell path leaves for the same
   call is read at build time and any difference is named in AC-2. {#r2}
3. **R3, the result is untouched.** Every hook returns what `next` gave it. No command, result
   or transcript row is rewritten. {#r3}
4. **R4, the tool-event builder (L128, Q34).** `cli._tool_event_fields` moves to
   `stm.tool_event_fields(tool_name, tool_input, *, cwd, tool_use_id, agent_id)`, with no shim
   left behind. It returns `terse`, `refs` and `detail` as today (the textless rule of d5
   included) plus `tool`, `cwd`, `tool_use_id` and `origin` (`agent:<agent_id>`, else
   `parent`). The shell hook and `rmx_focus_observe` both call it, and all three tool-call
   lines take its fields: the `tool` line, the git-milestone line, and the sweep's `abandoned`
   line from the park record. 21.5 phase B's capped `input_path` / `pattern` / `command`
   fields are not built here. {#r4}
5. **R5, the stop.** `turn.complete` per the event map; `summarize` keeps the generated
   `--timeout 8`. Subagent turns are told apart by `e.agentId`
   ([[plan-24-mod-transport#reprobe]] row 13). {#r5}
6. **R6, `tool.check` as a transport of the compiled table (plan D7).** {#r6}
   - **Where `decide` runs:** in Python, once. `rmx_rules_fire(event, envelope)` (24.2a R8)
     is `instructions.fire` behind a verb: the same table, `decide`, once-ledger, budget and
     ledger rows as `rmx rules fire`. No TS twin of the matcher.
   - **The prefilter:** `modgen` renders `instructions.prefilter_table` into
     `mod/src/generated/prefilter.ts` (24.4 R1); the mod calls the verb only on a hit. Parity:
     every unit's `fire` and `pass` fixture gives the same hit or miss in bash ERE and in TS.
   - **The envelope** is built from the event: `tool_name`, `tool_input`, `session_id`,
     `agent_id`, and `agent_type` from 24.5's agent map (tool events carry no type: row 11).
   - **The answer:** a deny returns `{decision: "deny", reason}` (shown: rows 3, 4); an `ask`
     and a `context` inject use the forms rows 6 and 7 establish; a pass returns `next(e)`'s
     verdict. The mod never returns `allow` of its own
     ([[refmatrix/adr-0007-instruction-architecture#dispatcher-allow]]).
   - **Every failure allows, counted:** a verb error, a busy daemon or a timeout returns
     `next(e)`, adds one to `rmx.health`'s failure count (24.5 R5), and is said at once
     on the status line and in one transcript line
     ([[refmatrix/adr-0007-instruction-architecture#dispatcher-failure]]).
   - **On or off:** `rules` joins `RMX_MOD_EVENTS`, and the shell dispatcher takes the guard,
     only when [[plan-24-mod-transport#reprobe]] rows 5 (background, fork, teammate,
     interactive), 6 (`ask`) and 7 (context with no decision) all read yes. Until then this
     leg is built, tested and off, and exactly one path enforces (the user, L361, Q132:
     "After rows 5-7 pass").
7. **R7, the stand-down (d8 to d10).** `hooks.py` gains `MOD_GUARD(event_class)`, prefixed to
   the moved entries when `mod_guard` is recorded: `[ -n "${RMX_MOD_LIVE:-}" ] && [ $(( $(date
   +%s) - RMX_MOD_LIVE )) -lt 45 ] && case ",${RMX_MOD_EVENTS:-}," in *,<class>,*) exit 0;;
   esac;`. Classes `prompt`, `tool` and `stop` are listed at deploy if rows 20 (the marker
   reaches the UserPromptSubmit, PreToolUse, PostToolUse and Stop hooks, interactively too;
   headless it reaches PreToolUse) and 24 (teammates) read yes; a no on either holds the
   deploy and goes to the lead. SessionStart hooks do not see the marker (row 20), and no
   SessionStart entry is moved. Timed with 24.0's harness: a guarded entry that stands
   down, and the dispatcher's miss path with the guard, each at a median of at most 10 ms.
   {#r7}
8. **R8, one failure surface.** The generated entries that still end `2>/dev/null || true`
   (`scan-prompt`, `curator status`, the PRIMER regeneration) go through `hooks._counted`
   like the four capture commands: counted in `hook_failures.jsonl`, said at the next
   SessionStart. No `hooks.stderr.log`. {#r8}
9. **R9, the call log (plan D12; L361, Q138).** The ring row of an Agent, Task, SendMessage or
   `mcp__*` call holds the tool name and its `tool_use_id` (d5, R4), never its text. On the mod
   path the `tool-pre` observe ALSO appends that call's full text (an Agent or Task `prompt`,
   a SendMessage `message`, an MCP call's string arguments), capped at 65,536 bytes per call
   with `truncated` and the full length recorded, to the session log
   `stm/<session>.calls.log`, and one line `tool_use_id offset length` to its index
   `stm/<session>.calls.idx`. {#r9}
   - ONE writer, `stm.call_log_append`, once per `tool_use_id`; ONE reader,
     `stm.call_log_get(session, tool_use_id)`, which reads the index and seeks to the record.
     It never scans the log.
   - Read on demand only: `rmx_focus(action="call_text", tool_use_id=…)` and its CLI twin.
   - Never injected and never an input: scan, recall, the composite, topics, `summarize`,
     digests, save-state and the handoff do not open it. A guard test over `src/` holds that
     the reader has one caller, and fails on a planted second one.
   - The log is runtime state beside the ring, reaped with it, never committed
     ([[feedback_no_raw_prompts_in_public_repo]]). The shell twin writes no log: U1 D2c stands
     unchanged on that path.

## Acceptance criteria {#acceptance}

1. **AC-1 (R1).** Against a test daemon over `rmxd-http.sock`: the `input` observe resolves
   before scan or recall is requested; `context` holds the scan and recall texts; one capture
   row and the delivered events are written, and a held-out item is withheld (U1); the same
   two verbs called with no `hook_event` write no capture; a failed scan leaves recall's text
   and one line. {#ac-1}
2. **AC-2 (R2, R4).** The same envelope pair through the shell hook and through
   `rmx_focus_observe` leaves equal ring events, timestamps aside, for a Read, a Bash `git
   commit` and a swept call; an Agent call is recorded by name only on both; a subagent's call
   carries `origin: agent:<id>`; both transports observing one `tool_use_id` leave ONE event; a
   refused call's events on the two paths are compared and a difference is listed, not hidden.
   {#ac-2}
3. **AC-3 (R3).** A Read then an Edit through the engine leaves the file's other bytes
   unchanged, and each hook's return equals `next`'s answer. {#ac-3}
4. **AC-4 (R5).** `turn.complete` in the main loop records one `say`, promotes and flushes;
   with `agentId` it only flushes. {#ac-4}
5. **AC-5 (R6).** Every compiled unit's `fire` and `pass` fixture gets the same decision from
   `rmx rules fire` and from `rmx_rules_fire`, with the same ledger row; the TS prefilter
   agrees with the bash one on every fixture, and a planted pattern that differs fails the
   parity test; a held daemon gives an allow and one counted failure; no code path returns
   `allow`. {#ac-5}
6. **AC-6 (R7).** With `mod_guard` recorded, every moved entry starts with its class guard and
   no other entry has one; under `bash -c` with a fresh marker and the class listed a guarded
   entry exits 0 without starting `rmx`, and with a 60 s old marker it runs; `rmx
   install-hooks --check` is clean after `--apply`; the two timings are in the summary. {#ac-6}
7. **AC-7 (R6, R7).** Rows 5, 6, 7, 19, 20 and 24 of [[plan-24-mod-transport#reprobe]] hold
   results before the deploy, and `RMX_MOD_EVENTS` lists exactly the classes they allow. {#ac-7}
8. **AC-8 (R8).** No generated `rmx` command contains `2>/dev/null` or `|| true` outside
   `_counted`. {#ac-8}
9. **AC-9, through the engine.** In a scratch project with `--plugin-dir mod` and a test
   store: one prompt, one tool call and one subagent tool call leave ring events under the
   session id `$.session.id()` gave. {#ac-9}
10. **AC-10 (R9).** An Agent call observed under a mod caller leaves a ring event with the tool
    name and `tool_use_id` and no prompt, and `call_text` for that id returns the prompt; a
    70,000-byte prompt comes back as 65,536 bytes with `truncated` and its full length; a
    second `tool-pre` for the id appends nothing; with every earlier record of the log
    overwritten by junk bytes the get for a later id still answers (it did not scan); the same
    envelope through the shell twin writes no log; a code word that is only in the prompt is
    absent from `summarize`'s digest and from the next prompt's context; the guard fails on its
    planted reader. {#ac-10}
11. **AC-11 (L425 (1)).** The recall push carries its whole channel: under a mod caller with
    `trigger="prompt"`, `rmx_memory_recall` writes the hold-out arm, the `cue` and the capture
    record that `cli.memory_cmds._RecallCall` writes today for the same prompt (equal rows, one
    path: the CLI's `--stdin-json` reaches them through the verb). {#ac-11}
12. **AC-12 (L425 (2)).** The mod's Stop flush does not wait on the sync: it returns once the
    hand-off is acknowledged (the CLI's `--async` today, `async_handoff`), and a recorded sync
    error is still said where the session shows it; or this AC names why the mod waits. {#ac-12}

## Tests and files {#files}

Tests extend the feature files (`tests/test_hooks.py` and its siblings for the render and the
guard, the STM ring tests for R4 and R9, the instruction dispatcher's tests for R6) and
`mod/tests/*.test.ts`; daemon behaviour runs on a real test daemon, never a patched `call`.
Re-applying the live hooks follows [[feedback_install_hooks_no_claude_reaps]]: back up
`settings.json`, `--apply`, diff. {#test-strategy}

| file | change |
|---|---|
| `mod/src/context.ts`, `observe.ts`, `stop.ts`, `rules.ts`, `standdown.ts`, `index.ts` | R1 to R3, R5 to R7 |
| `src/refmatrix/stm.py`, `refmatrix.cli` (the member holding `focus hook`) | the builder (R4); the call log's writer and reader (R9) |
| `src/refmatrix/verbs.py` | `rmx_focus` action `call_text` and its `CLI_ACTIONS` twin (R9) |
| `src/refmatrix/hooks.py` | `MOD_GUARD`, the `mod_guard` option, `_counted` on the three masked entries (R7, R8) |
| `.claude/settings.json`, `.claude/rmx-hooks.json` | regenerated by `rmx install-hooks --apply`, at the user's window |

## Cut on 2026-11-29 {#cut}

rel: derives-from -> [[spec-alignment-2026-11-26-reports#rows-14-16]]

| r7 item | why it left | where it is now |
|---|---|---|
| `tool.check` removed as scope creep (r2 s9) | ADR 0007 made it the transport of the compiled table | [[#r6]] |
| `refmatrix.injected`, `skip_block_shas`; `refmatrix.delivered`, `mentions`, `result_mentions` | a second delivered set (d3); the result-mention leg belongs to 21.5 phase B, frozen | the mod work |
| the `refmatrix:memory` section, the `prompt.context` block, `classic.SessionStart` handling | always-on text outside ADR 0007 `#always-on`; a shared block repeats I1.g's | the mod work |
| the `agent.spawn` brief (d17, R12, AC-13) | I1.g delivers agent-start context by SubagentStart, verified for foreground, background and fork (P9) | I1.g |
| reasoning capture by `session.append` (d13, d14, R5, AC-9, AC-10) | a new feature, not a transport | the mod work |
| `session.compact` (d12, R11, AC-11) | C1 replaced "promote then save-state"; the handoff entries stay shell (L361, Q139) | the mod work |
| `hooks.stderr.log` (d11) | a second failure surface beside `hook_failures.jsonl` (I1.b3) | [[#r8]] |
| `userConfig` knobs for k, scope, tokens, timeouts | d2 | 24.4 R1 |
| 24.0's "after window opens" (R10) | 24.0 is two harness runs | [[task-24.0-hook-cost-baseline]] |

Revisions r5 to r7 aligned the observe with 21.5: one builder, `origin`, no `used` event from
any hook or from the mod. Those rulings stand; their text is at `0044a4e3`. {#rev-r6}

The r7 additions (builder fields on the git-milestone and `abandoned` lines) are [[#r4]].
{#rev-r7}
