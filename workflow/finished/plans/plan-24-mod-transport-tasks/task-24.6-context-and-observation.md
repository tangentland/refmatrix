---
gmd: "0.1"
id: task-24.6-context-and-observation
title: "Task 24.6: context and observation move into the engine as a second transport — prompt.submit carries scan and recall, tool.call observes every tool with its result through one tool-event builder, turn.complete replaces the Stop entries, tool.check carries the compiled table, a session log keeps what the ring leaves out, the scan's relational block is labeled sparse rows; a shell entry stands down by class only where the mod's event is shown to fire"
tags: [task, plan-24, mod, hooks, context, observation, stm, fallback, instructions]
metadata:
  node_type: task
  status: approved
  created: 2026-10-20
  updated: 2026-12-05
---

# Task 24.6: context and observation move in {#root}

> Plan: [[plan-24-mod-transport]]
> Status: Approved by the user 2026-11-30 (L365); revised for build 2026-12-05 ([[#rev-2026-12-05]]:
> L479's S form folded in as R10, bug-549 to bug-552 placed, L425's AC-11 and AC-12 checked,
> every cited name checked against 0.91.0 and 24.5, the RED list). The user's answers are applied
> (L361: Q132, Q138, Q139). Open: re-probe rows 5, 6, 7 and 20 and the two rows the lead adds
> ([[#rev-reprobe]]); the questions in [[#rev-questions]]. R9's 65,536-byte cap (with
> `truncated` and the full length) and the `call_text` action are accepted (L365; 0 of 5,981
> calls over 64 KB in 30 days). Re-specified 2026-11-29 ([[#cut]]); the r7 text is at master
> `0044a4e3`.
> Depends on: [[task-24.2a-hook-verbs-explicit-session]] (every verb called here),
> [[task-24.5-mod-core]] (handshake, routing, outbox, the agent map, the sidecar table),
> [[task-24.4-generated-mod-surface]] (the generated hook arguments and prefilter), and the
> bug-fix group bug-549, bug-550, bug-551 ([[#rev-bugs]]), merged before RED.
> Critical path (L357): yes, one ch-bsd pass before the merge.

rel: part-of -> [[plan-24-mod-transport]]
rel: depends-on -> [[task-24.2a-hook-verbs-explicit-session]]
rel: depends-on -> [[task-24.5-mod-core]]
rel: depends-on -> [[task-24.4-generated-mod-surface]]
rel: implements -> [[plan-24-mod-transport#goals]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#split]]
rel: derives-from -> [[plan-24-mod-transport#reprobe]]
rel: derives-from -> [[spec-alignment-2026-11-26-reports#rows-14-16]]
rel: derives-from -> [[relational-context-form-2026-12#recommendation]]
rel: related-to -> [[task-U1-use-observations#d2c]]
rel: related-to -> [[feedback_install_hooks_no_claude_reaps]]
rel: related-to -> [[feedback_no_raw_prompts_in_public_repo]]
rel: related-to -> [[feedback_injection_presentation_rules]]

## Why {#why}

The hot hooks are where the integration is thinnest: three `UserPromptSubmit` processes race
(the `input` hook writes what `scan-prompt` and `recall` read), and `focus hook --event tool`
re-parses a stdin envelope to learn what a tool did, only for the tools its matcher lists. In
the engine the prompt events are ORDERED, a tool call is seen with its result, for every tool
and loop (G3), and the session is the engine's (G1). Nothing here is a new design (plan D7):
each row calls a verb the shell entry already calls, with the same arguments, budget and
ledger. The one change of form, the scan's relational block (R10, L479), is made in the verb,
so both transports inject the same bytes. The shell entries stay generated: a broken or absent
mod must not leave a session with nothing. {#why-lead}

## The event map {#event-map}

"Class" is the stand-down class of [[#r7]]. A row with no class is not moved by plan-24.
{#event-map-lead}

| generated shell entry today (`hooks._claude_hook_block`) | mod form | class |
|---|---|---|
| UserPromptSubmit: `scan-prompt` + `curator status`; `focus hook --event input`; `memory recall --stdin-json --k 12 --scope both --pack --timeout 5` | `prompt.submit`: `rmx_focus_observe(input)` AWAITED, then in parallel `rmx_scan_prompt`, `rmx_memory_recall(trigger="prompt")`, `rmx_curator(status)`; their `text`s are added per [[#r1]] | `prompt` |
| PreToolUse / PostToolUse on `FOCUS_CAPTURE_MATCHER`: `focus hook --event tool-pre` / `tool`; PostToolUse on edits: `sync --enqueue-only` | `tool.call`, every tool, every loop, the mod's own tools included: observe `tool-pre`, `await next(e)`, observe `tool` with the result, `rmx_sync(enqueue)` for an edit; the result is returned unchanged | `tool` |
| Stop: `sync --flush-queue --async`, `focus hook --event say`, `focus summarize --promote --timeout 8`; SubagentStop: the flush | `turn.complete`: main loop: `rmx_focus_observe(say, text=e.answer)`, `rmx_focus(summarize, promote=True)`, `rmx_sync(flush, handoff=true)`; with `agentId`: the flush | `stop` |
| PreToolUse / PostToolUse dispatcher: `rmx rules fire --event …` behind its shell prefilter | `tool.check` and `tool.call`'s post half: the project's sidecar prefilter, then `rmx_rules_fire` ([[#r6]]) | `rules`, off until [[#r6]]'s probes read |
| SubagentStart dispatcher (I1.g, window 2) | none: `agent.spawn` cannot key the once-ledger before the agent exists; the mod reads `agent.spawn` only for the agent map (24.5 R2) | — |
| C1's entries (`handoff gate / pulled / remind`, SessionStart `recall-state --handoff`, the PreCompact save or `handoff precompact`) and 10.3's marker entries | none: they stay shell entries (L361, Q139) | — |
| 1k's `handoff nudge` (UserPromptSubmit, PostToolUse); the launch ledger's `handoff agent --event launch` (PostToolUse `Agent`) and `--event stop` (SubagentStop) | none: each is its own entry and keeps running beside a guarded one | — |
| SessionStart: `focus hook --event session-start`, `memory recall --session-start`, `curator status`, the flush, the PRIMER regeneration, the memory bridge (`ingest-gmd --as-memory --detach`), the failure report, `rules fire --event SessionStart` | none: a `prompt.context` block is shared with every subagent, which would repeat I1.g's block; the PRIMER is `CLAUDE.md`'s import and the bridge is a memory path | — |
| InstructionsLoaded `rules loaded`; a Stop check entry once I1.e's Stop trigger is installed (re-probe row 18); the hand-written `.claude/hooks/*`; the user-global grep hooks; p20-0 | none | — |

## Decisions {#decisions}

| # | decision | reason |
|---|----------|--------|
| d1 | The input observation is awaited BEFORE scan and recall start | they read what it writes (21.1 R9's order); in the shell they race |
| d2 | Arguments and budgets are the generated ones: `--k 12 --scope both --pack`, the scan's budget (bytes, [[#r10]], q3), the timeouts and the recorded flags (`scan_prompt`, `memory_hooks`, `composite_every`, `stop_promote`) come from the ONE table `hooks.py` renders, emitted for the mod by `modgen` (24.4 R1). No `userConfig` field repeats one | the r7 text had `recall_k` 5 against the generated 12; two sources drift |
| d3 | What was delivered is the VERB's knowledge: the composite's sent marker and the `.emitted/` ledger, reset by 10.3's marker. The mod keeps no delivered set in `$.state` and passes no `skip_block_shas` | a second set is never reset at compaction ([[refmatrix/adr-0007-instruction-architecture#once]]) |
| d4 | On the mod path the push is a verb call that says so: with `caller.hook_event = "UserPromptSubmit"`, `rmx_scan_prompt` and `rmx_memory_recall` write 31.5's capture row, apply U1's held-out arm and emit the delivered events exactly as the CLI emitters do (24.2a R4; recall's half is AC-11). A verb call with no `hook_event` still writes no capture | 31.5 AC-0-11 pins "a verb call writes no capture"; without this the capture, the held-out arm and `cue` go dark on the mod |
| d5 | ONE ring policy on both transports: Agent, Task, SendMessage and `mcp__*` calls are recorded by tool name only (U1 D2c, L255). The mod also keeps each such call's full text in a session log keyed by `tool_use_id` ([[#r9]]) | the user, L361 (Q138): "I assume the ring holds a reference key that can be used for efficient log lookup/access" |
| d6 | A tool call seen by both transports is recorded once: the observe is idempotent by `tool_use_id` (24.2a R3), which the hook envelope and the mod event both carry, as the same string ([[plan-24-mod-transport#reprobe]] row 25) | the stand-down is then an economy, not what keeps the ring single |
| d7 | Engine writes go to the daemon on every call; a failed observe is an outbox entry (24.5 `engineWrite`), never a failed tool call; `$.state` holds no STM | 24.5 d7 |
| d8 | The stand-down marker is `$.env.set("RMX_MOD_LIVE", "<epoch s>")` and `RMX_MOD_EVENTS` (the class list), set first in `session.start` and refreshed every 10 s by its own timer (built by 24.5 R2 (0) with the list empty); the guard window is 45 s. The generated guard tests `[ -n "$RMX_MOD_LIVE" ]` before it calls `date`, so a session without the mod pays nothing | a dead mod must hand the events back within a minute; the dispatcher's miss path is held to 10 ms ([[refmatrix/adr-0007-instruction-architecture#dispatcher-cost]]) |
| d9 | The guard is a recorded option, `mod_guard` in `.claude/rmx-hooks.json`: the list of classes that move, written by `rmx install-hooks --apply --mod-guard <classes>` on the user's go, as `instructions` is (an event list). The shell guards exactly those classes and the mod works exactly those (q7) | `--check` re-renders from recorded flags; an install window is user-gated (ADR 0007 `#amend-7`); one switch, so exactly one transport carries a class |
| d10 | A class is guarded only when the mod's event is shown to fire in EVERY loop its shell entry fires in | `$.env` is one value per process; a deny or an observation must not depend on which loop made the call |
| d11 | No new always-on text, no reasoning capture, no rewrite of any row: the `refmatrix:memory` section, the `session.append` capture and the `agent.spawn` brief of r7 are cut | [[#cut]] |

## Requirements {#requirements}

1. **R1, the prompt (d1 to d4).** `prompt.submit`, main loop, the prompt being `e.text`: observe,
   then the three verbs in parallel, each with `caller.hook_event = "UserPromptSubmit"` and
   `caller.prompt_id` (`<session>:<n>`, `n` from `rmx.focus.promptSeq`, 24.5 R5); then `next`
   with their `text`s added, empty parts omitted, in the form re-probe row N1 establishes
   ([[#rev-reprobe]]; until it reads, the r7 form `next({ ...e, context: [...(e.context ?? []),
   ...texts] })`, and a different answer is a revision row before GREEN). `rmx_curator(status)`
   answers the line the shell entry prints as its `text` (the render moves into the verb; the
   mod renders nothing). The calls go through an engine-read entry beside 24.5's `engineWrite`
   that carries `caller` and `deadlineS` ([[#rev-table]] row 25). A failed part is one
   transcript line `rmx: prompt.submit: <part> unavailable: <type>: <message>` (24.5 R1's
   shape) and the others still arrive; each verb's envelope `warnings` are `$.ui.log` lines
   (24.5 d4). {#r1}
2. **R2, the tool call (d5 to d7).** `tool.call` for every tool, main loop and subagents:
   `tool-pre` awaited before `next`, `tool` after it with `result`, `tool_use_id` and
   `agent_id = e.agentId`. The tool's input is the event's own keys less the engine's (`tool`,
   `tool_use_id`, `agentId`: the batch 3 logs show the input spread on `e`), and `cwd` is
   `$.session.cwd()` until re-probe row N2 shows a loop's own (q6). The observe hook is
   registered in `register` BEFORE 24.5's per-tool serving hooks, so its `next` reaches them and
   a call to the mod's own `mcp__rmx__*` tool is observed with its answer. An edit (`Edit`,
   `Write`, `MultiEdit`, `NotebookEdit`) enqueues the paths the observe's answer names (`refs`,
   the builder's, q10) with `rmx_sync(enqueue)`. The shell matcher (`FOCUS_CAPTURE_MATCHER`: ten
   tool names and `mcp__refmatrix__*`) covers part of what the mod covers, so the deploy is a
   regime mark for every count read off the ring (U1's `mode`, 31.5). A call the permission
   check refused comes back from `next` with `isError` ([[plan-24-mod-transport#reprobe]]
   row 4) and is recorded as a `tool` event holding the refusal; what the shell path leaves for
   the same call is read at build time and any difference is named in AC-2. {#r2}
3. **R3, the result is untouched.** Every hook returns what `next` gave it. No command, result
   or transcript row is rewritten. {#r3}
4. **R4, the tool-event builder (L128, Q34).** The builder that 24.2a moved to
   `stm_capture._tool_event_fields(d)` becomes the public
   `stm_capture.tool_event_fields(tool_name, tool_input, *, cwd, tool_use_id, agent_id)`, with
   no shim left behind (`cli/focus_cmds.py`'s import of the old name goes). It returns `terse`,
   `refs` and `detail` as today (the textless rule of d5 included) plus `tool`, `cwd`,
   `tool_use_id` and `origin` (`agent:<agent_id>`, else `parent`). Its dropped bulk keys are one
   constant, `stm_capture.RING_DROPPED_KEYS`, which `instructions` imports instead of its own
   copy; `instructions._ring_call` reads the event's `tool` before `terse`'s first word. The
   shell hook and `rmx_focus_observe` both call it (through `stm_capture.observe`), and all three
   tool-call lines take its fields: the `tool` line, the git-milestone line, and the sweep's
   `abandoned` line from the park record (`Stm.inflight_begin` keeps the four new fields).
   21.5 phase B's capped `input_path` / `pattern` / `command` fields are not built here. With
   `origin` present, `Stm.events_n` stops counting a subagent's events (its rule since 19.0
   R2): a regime mark for `composite_every`. {#r4}
5. **R5, the stop.** `turn.complete` per the event map; `summarize` keeps the generated
   `--timeout 8` (declared 60 s, so a submit whose job deadline is 8, polled, 24.5 d16). The
   flush is the hand-off of AC-12. Subagent turns are told apart by `e.agentId`
   ([[plan-24-mod-transport#reprobe]] row 13). {#r5}
6. **R6, `tool.check` as a transport of the compiled table (plan D7).** {#r6}
   - **Where `decide` runs:** in Python, once. `rmx_rules_fire(event, session, envelope)`
     (24.2a R8) is `instructions.fire` behind a verb: the same table, `decide`, once-ledger,
     budget and ledger rows as `rmx rules fire`. No TS twin of the matcher.
   - **The prefilter:** the PROJECT's sidecar (`.claude/rmx-instructions.prefilter`), read at
     the handshake and held by 24.5 (R2 (i), `sidecarTable()`), through the generated
     `prefilterFires(event, raw, table)`; the mod calls the verb only on a hit. The generated
     `PREFILTER` (this repo's `instructions.delivery_prefilter` plus the limits literals) is the
     parity set: every unit's `fire` and `pass` fixture gives the same hit or miss in bash ERE
     and in TS (24.4, green).
   - **The envelope** is built from the event: `hook_event_name`, `tool_name`, `tool_input`,
     `session_id`, `cwd` (R2's), `tool_response` on the post half, and `agent_id` with
     `agent_type` from 24.5's agent map (`agentTypeOf`; tool events carry no type: row 11) ONLY
     when `e.agentId` is set, as the hook envelope does (`LIMITS_LITERAL` and `who:` read the
     key's presence). Its JSON is the `raw` the prefilter reads.
   - **The answer:** a deny returns `{decision: "deny", reason}` (shown: rows 3, 4); an `ask`
     and a `context` inject use the forms rows 6 and 7 establish; a pass returns `next(e)`'s
     verdict. The mod never returns `allow` of its own
     ([[refmatrix/adr-0007-instruction-architecture#dispatcher-allow]]).
   - **Every failure allows, counted:** a verb error, a busy daemon or a timeout returns
     `next(e)`, adds one to `rmx.health`'s failure count (24.5 R5), and is said at once
     on the status line and in one transcript line
     ([[refmatrix/adr-0007-instruction-architecture#dispatcher-failure]]).
   - **On or off:** `rules` joins the recorded `mod_guard` (d9), and so `RMX_MOD_EVENTS` and the
     shell dispatcher's guard, only when [[plan-24-mod-transport#reprobe]] rows 5 (background,
     fork, teammate, interactive), 6 (`ask`) and 7 (context with no decision) all read yes.
     Until then this leg is built, tested and off, and exactly one path enforces (the user,
     L361, Q132: "After rows 5-7 pass").
7. **R7, the stand-down (d8 to d10).** `hooks.py` gains `MOD_GUARD(event_class)`, prefixed to
   the moved entries of each class the recorded `mod_guard` lists (outside `_counted`, so a
   stand-down is no failure): `[ -n "${RMX_MOD_LIVE:-}" ] && [ $(( $(/bin/date +%s) -
   RMX_MOD_LIVE )) -lt 45 ] && case ",${RMX_MOD_EVENTS:-}," in *,<class>,*) exit 0;; esac;`.
   The mod reads `mod_guard` from the recorded flags at the handshake (24.5 R2 (i)), sets
   `RMX_MOD_EVENTS` to it, and does a class's work only when it is listed (q7). A class may be
   recorded once its rows read yes: `prompt` on row 20 (UserPromptSubmit, interactively) and
   row N1; `tool` on row 20 (PreToolUse and PostToolUse, interactively) and row 5's fork and
   teammate legs for `tool.call` (d10); `stop` on row 20 (Stop and SubagentStop,
   interactively); `rules` per [[#r6]]. Row 24 reads yes (batch 4). A no holds that class and
   goes to the lead. SessionStart hooks do not see the marker (row 20), and no SessionStart
   entry is moved. Timed with 24.0's harness: a guarded entry that stands down, and the
   dispatcher's miss path with the guard, each at a median of at most 10 ms. {#r7}
8. **R8, one failure surface.** The generated entries that still mask (`scan-prompt …
   2>/dev/null || true`, both `curator status || true`, the PRIMER regeneration's `>/dev/null
   2>&1 || true`, the edit enqueue's `( python3 -c … 2>/dev/null || true )`) go through
   `hooks._counted` like the four capture commands: a non-zero exit counted in
   `hook_failures.jsonl`, said at the next SessionStart. CF1's reporter stays the surface for
   exit-0 stderr (`hook_reports.REPORTED`), and `curator status` joins it (bug-534: `_counted`
   sees no exit-0 warning). With the `instructions` option off the four capture commands keep
   their mask, byte for byte (I1.b3 d9). No `hooks.stderr.log`. {#r8}
9. **R9, the call log (plan D12; L361, Q138).** The ring row of an Agent, Task, SendMessage or
   `mcp__*` call holds the tool name and its `tool_use_id` (d5, R4), never its text. On the mod
   path (`caller.invocation == "mod"`, set by the verb host and by `rmx verb run`) the
   `tool-pre` observe ALSO appends that call's full text (an Agent or Task `prompt`, a
   SendMessage `message`, an MCP call's string arguments), capped at 65,536 bytes per call
   with `truncated` and the full length recorded, to the session log
   `stm/<session>.calls.log`, and one line `tool_use_id offset length` to its index
   `stm/<session>.calls.idx`. {#r9}
   - ONE writer, `stm.call_log_append`, once per `tool_use_id`; ONE reader,
     `stm.call_log_get(session, tool_use_id)`, which reads the index and seeks to the record.
     It never scans the log.
   - Read on demand only: `rmx_focus(action="call_text", tool_use_id=…)` and its CLI twin
     `rmx focus call-text` (a `CLI_ACTIONS` row).
   - Never injected and never an input: scan, recall, the composite, topics, `summarize`,
     digests, save-state and the handoff do not open it. A guard test over `src/` holds that
     the reader has one caller, and fails on a planted second one.
   - The log is runtime state beside the ring, never committed
     ([[feedback_no_raw_prompts_in_public_repo]]); `Stm.clear` removes it with the ring, and its
     reap is q8 (the ring itself has none). The shell twin writes no log: U1 D2c stands
     unchanged on that path.
10. **R10, the relational block (L479; [[relational-context-form-2026-12#recommendation]]).**
    Each scan section (`scan.scan_prompt`'s symbol tiers and its content bundle, rendered by
    `render_text_spans` today) renders as S, labeled sparse rows, in the verb, so the shell
    command and the mod inject the same bytes (q1). `rmx context`'s CLI text stays P (a pull);
    the topic composite keeps its render (q4); the dense grid is not used. {#r10}
    - **Legend:** one line per cell code the block uses, naming the relation and its direction
      from the anchor (`cr = calls the anchor (a caller)`), read from the one direction table,
      keyed by (anchor kind, linkage), that `render_text`'s labels read after bug-549's fix.
    - **Rows:** one per entity in bundle rank, `#<rank> <id> [<kind>] @<path>`, then its
      non-empty cells only (`code`, or `code:value` with `L<n>` the edge's line, `w<x>` a
      weight), then the row total `n=<cells>`. A cell names its code; nothing is read by
      column position.
    - **Stable ids:** `<id>` is the entity name `rmx context <id>` resolves; it is how a row's
      prose is fetched.
    - **Prose out of the block:** snippets, tldrs and bodies are never in a row. Per section,
      after its rows, a block labelled by kind (`memory`, `doc`, `code`) carries the top-ranked
      ones under the same budget (q2).
    - **The byte cap (bug-552):** every stop on this path counts UTF-8 bytes against the
      channel's budget (`hook_budget` `scan_prompt`, 9,000 B), never `len // 4` or
      `estimate_tokens` (q3). Rows and sections past it are named by id in one line
      (`+N more: rmx context <id> …`), never dropped unsaid.
    - **Spans:** the renderer returns `(text, items)` with `render_text_spans`' item fields, so
      U1's hold-out withholds a row and 31.5's capture records its span as today.

## Acceptance criteria {#acceptance}

1. **AC-1 (R1).** Against a test daemon over `rmxd-http.sock`: the `input` observe resolves
   before scan, recall or curator is requested; the added texts hold the scan, recall and
   curator texts; one capture row per verb and the delivered events are written, and a
   held-out item is withheld (U1); the same two verbs called with no `hook_event` write no
   capture; a failed scan leaves the other texts and one line. {#ac-1}
2. **AC-2 (R2, R4).** The same envelope pair through the shell hook and through
   `rmx_focus_observe` leaves equal ring events, timestamps aside, for a Read, a Bash `git
   commit` and a swept call, each carrying the builder's `tool`, `cwd`, `tool_use_id` and
   `origin`; an Agent call is recorded by name only on both; a subagent's call carries `origin:
   agent:<id>`; both transports observing one `tool_use_id` leave ONE event; a refused call's
   events on the two paths are compared and a difference is listed, not hidden. {#ac-2}
3. **AC-3 (R3).** A Read then an Edit through the engine leaves the file's other bytes
   unchanged, and each hook's return equals `next`'s answer while the call is observed. {#ac-3}
4. **AC-4 (R5).** `turn.complete` in the main loop records one `say`, promotes and flushes;
   with `agentId` it only flushes. {#ac-4}
5. **AC-5 (R6).** Every compiled unit's `fire` and `pass` fixture gets the same decision from
   `rmx rules fire` and from `rmx_rules_fire`, with the same ledger row; the TS prefilter
   agrees with the bash one on every fixture, and a planted pattern that differs fails the
   parity test; with `rules` recorded, a sidecar hit calls the verb with R6's envelope and a
   miss calls nothing; a held daemon gives an allow and one counted failure; no code path
   returns `allow`. {#ac-5}
6. **AC-6 (R7).** With `mod_guard` recorded, every moved entry of a listed class starts with
   its class guard and no other entry has one; under `bash -c` with a fresh marker and the
   class listed a guarded entry exits 0 without starting `rmx`, and with a 60 s old marker it
   runs; `rmx install-hooks --check` is clean after `--apply`; the mod lists and works exactly
   the recorded classes; the two timings are in the summary. {#ac-6}
7. **AC-7 (R6, R7).** Rows 5, 6, 7 and 20 of [[plan-24-mod-transport#reprobe]], and the rows
   N1 and N2 the lead adds, hold results before the deploy, and the recorded `mod_guard`
   lists exactly the classes they allow. {#ac-7}
8. **AC-8 (R8).** Under every option setting the producer census walks, no generated `rmx`
   command contains `2>/dev/null` or `|| true` outside `_counted`, except the four capture
   commands with the `instructions` option off; `curator status` is REPORTED. {#ac-8}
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
12. **AC-12 (L425 (2)).** The mod's Stop flush does not wait on the sync: it calls
    `rmx_sync(flush, handoff=true)` (q5), routed synchronous by a declared bound of at most
    25 s, and returns once the hand-off is acknowledged (`queued`, as the CLI's `--async`
    does); a recorded sync error in the ack (`sync_errors`) is one transcript line and a status,
    where the session shows it. {#ac-12}
13. **AC-13 (R10).** Through the hook's `rmx scan-prompt` command and through
    `rmx_scan_prompt` on one test store: a named function's section is a legend and labeled
    sparse rows, its callers under the caller code and its callees under the callee code, for
    a concept anchor and a code anchor; no row holds a snippet, and a block labelled by kind
    does; a byte budget is never exceeded and the rows past it are named by id; a held-out row
    is withheld and the capture names its span; the two entry points inject the same bytes.
    {#ac-13}

## Tests and files {#files}

Tests extend the feature files: `tests/test_hooks.py` and `tests/test_hook_wiring.py` (the
render, the guard, the mask census), `tests/test_stm.py` (R4, R9), `tests/test_use_observations.py`
(AC-11), `tests/test_verb_host_http.py` (AC-1 over the socket), `tests/test_sync_fails_loudly.py`
(AC-12), `tests/test_scan_prompt_block_order.py` (R10), `tests/test_verb_actions.py` (the curator
`text`), and `mod/tests/*.test.ts` (`context`, `observe`, `stop`, `rules`, `standdown`) through
24.5's `world` and `harness` (`mod/tests/support.ts`). Daemon behaviour runs on a real test
daemon, never a patched `call`. Re-applying the live hooks follows
[[feedback_install_hooks_no_claude_reaps]]: back up `settings.json`, `--apply`, diff. The list
is [[#red-list]]. {#test-strategy}

| file | change |
|---|---|
| `mod/src/context.ts`, `observe.ts`, `stop.ts`, `rules.ts`, `standdown.ts`, `index.ts`, `route.ts` (the engine-read entry) | R1 to R3, R5 to R7 |
| `src/refmatrix/stm_capture.py`, `src/refmatrix/stm.py`, `cli/focus_cmds.py` | the builder and `RING_DROPPED_KEYS`, the park record's fields (R4); the call log's writer and reader, `Stm.clear`, `focus call-text` (R9) |
| `src/refmatrix/instructions.py` | `RING_DROPPED_KEYS` imported; `_ring_call` reads `tool` (R4) |
| `src/refmatrix/verbs.py`, `cli/memory_cmds.py`, `cli/hub_cmds.py`, `cli/ingest_cmds.py` | `rmx_focus` `call_text` and its `CLI_ACTIONS` row (R9); `rmx_curator` status `text` (R1); `_RecallCall`'s push half into `rmx_memory_recall` (AC-11); `rmx_sync`'s public hand-off (AC-12) |
| `src/refmatrix/context.py`, `src/refmatrix/scan.py` | the S renderer and the byte stops (R10) |
| `src/refmatrix/hooks.py`, `src/refmatrix/hook_reports.py`, the `install-hooks` member | `MOD_GUARD`, the `mod_guard` option (R7); `_counted` on the masked entries, `curator status` REPORTED (R8) |
| `mod/src/generated/*` | regenerated by `modgen`: `rmx_focus`, `rmx_sync`, `rmx_curator` change their schema hash (and `rmx_scan_prompt`, `HOOK_ARGS` under q3) |
| `tools/split_maps/cli.json` | any CLI helper that moves out of its member (bug-484's class) |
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

## Revision 2026-12-05 (for build: L479, bug-549 to bug-552, L425, 0.91.0, the RED list) {#rev-2026-12-05}

rel: derives-from -> [[ledger-rulings#rulings]]
rel: derives-from -> [[relational-context-form-2026-12#defects]]
rel: depends-on -> [[task-24.5-mod-core#rev-2026-12-04]]
rel: depends-on -> [[impl-task-24.2a-hook-verbs-explicit-session#open]]
rel: depends-on -> [[task-cf1-hook-report-surface#check]]
rel: evidence-for -> [[bug_registry#new]]
rel: derives-from -> [[mod-probe-batch3-results]]
rel: derives-from -> [[mod-probe-batch4-results#run2]]

L476 resumes plan-24; this is 24.6's revision for build (arch-246), as 24.5's was (L476).
Every name, file, field and error the spec cites was checked with `rg -n` over `src/`, `mod/`
and `tests/` at `8a027706` (master `c264e680`, 0.91.0, with red-245's tests), against 24.5's
spec and the exports red-245's tests pin (`engineWrite`, `agentTypeOf`, `parseSidecar`,
`sidecarTable`; the lead re-checks them at 24.5's merge). The event shapes come from the batch 3
`probe.log` files (`prompt.submit` keys `text, wait, origin`; `tool.call` keys the tool's input
plus `tool`, `tool_use_id`; `turn.complete` keys `answer, durationMs, isAborted, turnId, reason,
usage`). A row marked ARCH-DRIFT is in another owner's text and is not edited here. {#rev-lead}

| # | kind | point | at 0.91.0 (`8a027706`) | change |
|---|---|---|---|---|
| 1 | L479 | the injected relational form | scan renders P: `render_text_spans` at `scan.py:1402,1476,1514,1533` | R10, AC-13 |
| 2 | bug-552 | the injected budgets | `scan.py:1477,1535` stop on `len(rendered) // 4`; `build_context(max_tokens=per_concept_tokens)` admits by `estimate_tokens` (`context.py:55,1030`); the hook clamp counts bytes (`hook_budget.py:41`, `scan_prompt` 9,000) | R10's byte cap, inside 24.6 ([[#rev-bugs]]); d2; q3 |
| 3 | bug-549, 550, 551 | the bundle and P's labels | `context.py:40` (`LINKAGE_LABELS`), `:1502` (`_single_location`), `:1199` (`_concept_rows`) | a prerequisite bug-fix group ([[#rev-bugs]]); R10 reads its direction table and location helper |
| 4 | L425 (1) | AC-11 as written | `_RecallCall` at `cli/memory_cmds.py:1434` still holds the push's hold-out arm, `cue` and capture record; the verb emits only the events (24.2a `#open`) | holds as written; d4 points at it; files table gains `cli/memory_cmds.py` |
| 5 | L425 (2) | AC-12 as written | `async_handoff` is `**internal` (`verbs.py:3411,3423`); `Verb.run` passes only declared parameters (`verbs.py:129-131`), so a mod-sent `async_handoff` is dropped unsaid and the call is a `flush`, declared 60 s, `submit` in `ROUTES`: the waiting drain | AC-12 cannot pass as written: `rmx_sync` gains a public hand-off flag with its own bound of at most 25 s, so `ROUTES` computes `sync` (q5); R5, AC-12 |
| 6 | drift | R1's delivery form | batch 3 `probe.log`: `prompt.submit` carries `text, wait, origin`, no `context`; no record shows text a hook adds at `prompt.submit` reaching the model; row 7 found two `context` forms NOT delivered on tool events | R1 names `e.text`; the form waits on row N1 ([[#rev-reprobe]]) |
| 7 | drift | R2's event shape | the tool's input is spread on `e` beside `tool`, `tool_use_id` (and `agentId`); no `cwd` key in any logged `tool.call` | R2: input = the event's keys less the engine's; `cwd` per q6 and row N2 |
| 8 | drift | R4's source | the builder is `stm_capture._tool_event_fields(d)` (`stm_capture.py:205`, 24.2a), imported back at `cli/focus_cmds.py:708`; `instructions.py:126,1904,1926` and `tests/test_instruction_units.py:890` still say `cli._tool_event_fields` | R4: `stm_capture.tool_event_fields`, no shim |
| 9 | drift | a second copy of the dropped keys | `instructions.RING_DROPPED_KEYS` (`instructions.py:129`) repeats the builder's slim keys (`stm_capture.py:236-237`); `_ring_call` (`:1902`) reads the tool from `terse` | R4: one constant in `stm_capture`; `_ring_call` reads `tool` |
| 10 | drift | R4's `origin` | `observe` takes `agent_id` (`stm_capture.py:274`) and records none of it; the park record keeps `terse, refs, detail, sig` (`stm.py:1395`), so the sweep's line (`stm.py:1425`) has no `tool_use_id`; `events_n` (`stm.py:1449`) counts `origin` parent or absent | R4 as written, plus the park fields and the `events_n` regime mark |
| 11 | drift | the matcher against d5 and the mod's tools | `FOCUS_CAPTURE_MATCHER` (`hooks.py:142`) has no `Task` (the builder's `_TEXTLESS_TOOLS` has it, `stm_capture.py:202`); `mcp__refmatrix__.*` misses the mod's `mcp__rmx__*` | R2 as written (the mod covers more; the regime mark); 24.8 sweeps the matcher |
| 12 | drift | the mod's own tools under R2 | 24.5 serves `mcp__rmx__<t>` at `tool.call` per tool and does not call `next` for it (24.5 R1, R11) | R2: the observe hook is registered first, so it wraps them |
| 13 | drift | R1's curator text | `rmx_curator` status answers `{entries, token, spool}` (`verbs.py:3732`); the line is rendered by the CLI (`cli/hub_cmds.py:866`, `curator_status` 500 B) | R1: the render moves into the verb (`text`); no TS render |
| 14 | drift | the event map's UserPromptSubmit, PostToolUse, SubagentStop | 0.91.0 also renders `handoff nudge` (`hooks.py:630-638`, 1k D3), the launch ledger's `handoff agent` (`hooks.py:745`) and the failure report (`hooks.py:700`) | the event map: none moves |
| 15 | drift | the event map's SessionStart | "`focus context` on resume" is gone (1k D8 folded it into the handoff file, `hooks.py:347-350`) | struck |
| 16 | drift | R6's prefilter source | L443 a5: the project's sidecar held by 24.5 (`sidecarTable()`), `prefilterFires(event, raw, table)` (`prefilter.ts:570`); `PREFILTER` is built from `instructions.delivery_prefilter` plus `LIMITS_LITERALS` (`tests/test_modgen.py:443`), not `prefilter_table` | R6 |
| 17 | drift | R6's envelope | `decide` reads `cwd` for `where:` binds (`instructions.py:1620,1700-1720`); the post leg runs `checks.leg_calls(cmd, cwd)` (`:2790`); `LIMITS_LITERAL = "agent_id"` (`:2433`) keys on the key's presence | R6: `hook_event_name`, `cwd`, `tool_response` (post); `agent_id`, `agent_type` only for a subagent |
| 18 | drift | AC-5's parity halves | green at HEAD: `tests/test_instruction_dispatch.py:1390` (CLI and verb decisions and ledger rows), `tests/test_modgen.py:443` and `mod/tests/prefilter.test.ts` (TS and bash) | guards, not REDs ([[#red-guards]]) |
| 19 | drift | R7's row 20 list | class `stop` holds the SubagentStop flush; R7 listed UserPromptSubmit, PreToolUse, PostToolUse and Stop | R7: SubagentStop added |
| 20 | drift | d10 for class `tool` | `tool.call` is shown for the main loop, foreground and background subagents (2.1.304, batch 2 #p3), for a teammate only on the mod's own tool (batch 4 run 2), never for a fork | R7: `tool` also waits on row 5's fork and teammate legs |
| 21 | drift | a class listed while its guard is absent | `RMX_MOD_EVENTS` is the mod's; the guard exists only when `mod_guard` is recorded (user-gated): before the window both transports would inject the prompt texts and record `say` twice | d9, R7: `mod_guard` records the class list; the mod works exactly those (q7) |
| 22 | drift | R8 against CF1 | CF1 (L458) records the stderr of `hook_reports.REPORTED` (`scan-prompt`, `memory recall`, `handoff remind`) from inside the command; the render still masks `scan-prompt` (`hooks.py:513`), `curator status` (`:448`, `:516`; bug-534), the PRIMER (`:440`) and the enqueue (`:390`); option off, the captures' mask is by design (`:782`, I1.b3 d9) | R8 and AC-8 restated; bug-534 folded (the same command) |
| 23 | drift | AC-7's rows | row 24 reads yes (batch 4 run 2); row 19 (`session.compact` for a subagent) gates nothing here since compaction left with the cut | AC-7: rows 5, 6, 7, 20, N1, N2 |
| 24 | drift | R9 "reaped with it" | the ring is never trimmed (`stm.py:1336`) and no STM reap exists; `Stm.clear` (`stm.py:1534`) removes the ring, graph, tasks and marks | R9: `clear` removes the log; its reap is q8 |
| 25 | drift | the 24.5 entries 24.6 calls | red-245 pins `engineWrite($, verb, args)` (`mod/src/route.ts`, no `caller`); scan, recall and curator are reads that need `caller.hook_event` and `prompt_id` (`client.ts:12,152` carry `caller`) | R1: an engine-read entry beside `engineWrite` in `route.ts` (GREEN's of 24.6 unless green-245 adds one; the lead re-checks at 24.5's merge) |
| 26 | drift | R1's failure line | 24.5 R1's catch writes `<plugin>: <event>: <type>: <message>` | R1: `rmx: prompt.submit: <part> unavailable: …` |
| 27 | drift | R5's summarize | `rmx_focus` summarize is declared 60 s, `submit` in `ROUTES`; 24.5 d16 makes the call's `timeout` the job's deadline | R5: a submit with deadline 8, polled |
| 28 | drift | R9's `call_text` and R1's curator text | `rmx_focus` and `rmx_curator` are model tools; a new action or field changes their schema hash, so `mod/src/generated/*` re-render and 24.5 d3 registers each only against a store of the same hash | files table: `mod/src/generated/*` |
| 29 | held | the rest the spec cites | `_claude_hook_block` (`hooks.py:319`), `FOCUS_CAPTURE_MATCHER` (ten names), `hook_args` and `HOOK_ARGS` (`hooks.py:97`, `hookargs.ts`: k 12, scope both, pack, max_tokens 2000, timeouts 5 and 8, the four flags), `_counted` (`:787`), `HOOK_FAILURES_REL`; `rmx_focus_observe` (`verbs.py:3137`, `idempotent_by` `tool_use_id`) and `recorded_tool_use` (`stm_capture.py:256`); `rmx_scan_prompt` (`:3163`, the push's capture and hold-out under `push_caller`, `rmx switch scan-prompt off`, `stm.is_agent_message`); `rmx_memory_recall` `trigger` (`:1470`); `rmx_rules_fire` (`:3441`), `instructions.fire` (`:2913`), `decide` (`:1731`); `Caller` (`caller.py`) and the host's caller wiring (`verbs_host.py:630,855`); `HTTP_SOCKET_NAME` `rmxd-http.sock` (`daemon.py:44`); `CLI_ACTIONS` (`verbs.py:4694`); ADR 0007 `#once`, `#dispatcher-cost`, `#dispatcher-allow`, `#dispatcher-failure`, `#amend-7`; `turn.complete`'s `answer` (batch 3 run 4) | no change |

{#rev-table}

### Where bug-549 to bug-552 are fixed {#rev-bugs}

- **bug-549 (P's `CALLS` / `CALLED BY` backwards for a concept anchor): a prerequisite.** S's
  legend is that direction table; fixed first, as one table keyed by (anchor kind, linkage)
  that P's labels read, S is built on it and P (the pull output) is right too. {#bug-549-place}
- **bug-550 (no file for a non-code content hit): a prerequisite, in the same group.** S's
  `@<path>` reads the same location helper, so a non-code hit has its file in both forms.
  {#bug-550-place}
- **bug-551 (a section anchor's inbound edges missing): a prerequisite, in the same group.**
  It decides what a section's bundle holds, for `rmx context` and scan alike; fixed after RED,
  a section-anchor test would fail for a 1-row bundle, not for S. {#bug-551-place}
- **bug-552 (`estimate_tokens` 1.7x to 2x under): inside 24.6 (R10's byte cap).** The injected
  budgets are 24.6's (d2), and S changes the bytes per row, so every stop on the injection
  path counts bytes against the hook's own byte budget. The pull's `max_tokens` (`rmx context`,
  `rmx_context`) keeps `estimate_tokens`; the row stays open for it, and no 24.6 output
  depends on it. {#bug-552-place}

The three prerequisites are one bug-fix group (adjacent rows, one code area, `context.py`'s
renderer and `_concept_rows`): one agent, no red run, merged before 24.6's RED (L413-L415).
{#bug-group}

### What the re-probe rows could change {#rev-reprobe}

- **Row 5** (`tool.check` in background, fork, teammate and interactive loops): a no in any
  loop keeps `rules` off and the shell dispatcher enforcing; logged beside `tool.call` in the
  same run, a missing `tool.call` in a fork or a teammate's own tool holds class `tool` too
  (d10). {#rp-5}
- **Row 6** (`ask`, default and auto mode): a no keeps `rules` off while any compiled unit can
  decide `ask` (window 1 runs in ask mode, L351); there is no per-decision split, since exactly
  one path enforces. {#rp-6}
- **Row 7** (context beside an allowed call): no working form keeps `rules` off while any unit
  injects context; a form found sets R6's `context` answer. {#rp-7}
- **Row 18** (`turn.complete` holds a stop): nothing in 24.6 relies on it (the Stop check entry
  stays shell); a yes opens only the mod work's Stop check. {#rp-18}
- **Row 19** (`session.compact` for a subagent): nothing in 24.6 relies on it since the cut;
  it leaves AC-7. {#rp-19}
- **Row 20** (the marker reaches UserPromptSubmit, PostToolUse, Stop and SubagentStop,
  interactively): a no for an event holds its class, since the shell would run beside the mod:
  `prompt` would inject scan and recall twice, `stop` would record `say` twice; `tool` is
  deduplicated by d6 and costs only the second process. {#rp-20}
- **Row N1, proposed (the lead's; ARCH-DRIFT in plan-24 `#reprobe`):** what a `prompt.submit`
  hook can add that the model reads, per prompt, in `-p` and interactively (a `context` entry,
  text appended to the prompt, `$.session.append`), and whether a size cap applies. No answer
  holds class `prompt`; another form than `context` is a revision row to R1. {#rp-n1}
- **Row N2, proposed (the lead's):** whether a `tool.call` event names the calling loop's cwd
  (a subagent working in a clone), and `$.session.cwd()`'s value there. A loop cwd that differs
  from the session's means R4's git milestones and R6's `where:` units read the wrong directory
  on the mod path (q6). {#rp-n2}

### The user's answers (L497, 2026-12-05) {#rev-answers}

Q231: q1, q2, q4, q5, q6, q7, q9, q10 as recommended. Two amendments govern the text where it differs: **q3** one byte budget per channel, and the overflow line (`+N more: rmx context <id> …`) rides outside it under its own small cap (ids up to the cap, then a count), so the content keeps the whole budget and the hook's clamp is the budget plus that cap (R10's byte cap, AC-13). **q8** the call log keeps the session archive's rules (`scripts/archive-transcripts.sh`): no age reap, never committed, deleted only on the user's word, reached by 34.1b's secret forget like a transcript (R9). {#rev-answers-body}

### Questions (one line each) {#rev-questions}

- **q1 (R10):** S in the verb, so the shell command and the mod inject the same bytes
  (recommended; one verb, one text, the fallback reads the same), or a mod-only form? {#rq1}
- **q2 (R10):** prose per section after its rows, in a block labelled by kind under the same
  budget (recommended: the ranking stays the cut order), or ids only, prose by pull? {#rq2}
- **q3 (R10, d2):** the generated `--max-tokens 2000` and `HOOK_ARGS`' `max_tokens` give way to
  the channel's byte budget (recommended: one budget, in the unit the cap counts), or stay with
  a measured bytes-per-token rate? {#rq3}
- **q4 (R10):** the topic composite keeps its own render (recommended; not a bundle), or takes
  S? {#rq4}
- **q5 (AC-12):** `rmx_sync` gains `handoff: bool` with a `timeouts` entry `handoff` of at most
  25 s, replacing `flush-async` (recommended), or an action `flush_async`? {#rq5}
- **q6 (R2, R6):** the cwd the mod passes: `$.session.cwd()` until row N2 shows a loop's own
  (recommended), or hold the cwd-reading parts (git milestones, `where:` units) for N2? {#rq6}
- **q7 (d9, R7):** `mod_guard` records the class list and the mod works exactly those classes
  (recommended: one switch, one transport per class), or the mod works every class it built and
  both transports run until the user's window? {#rq7}
- **q8 (R9):** reap the call log, which holds raw prompts, by age on append (as
  `jsonl_ledger`, recommended), or keep it as long as the ring, which is never reaped? {#rq8}
- **q9 (R1):** curator status on the mod path every prompt (as the shell does today), or only
  on change (10.4b, the third injection rule; recommended once 10.4b's marker exists)? {#rq9}
- **q10 (R2):** an edit's enqueued paths are the observe answer's `refs`, one Python rule
  (recommended; `NotebookEdit`'s `notebook_path` is read by neither the builder nor the
  shell's enqueue today), or a TS extraction with a parity test? {#rq10}

### The lead's rulings on RED's issues (2026-12-06) {#red-rulings}

red-246's notes (`task-24.6-red-notes.md` `#issues`, RED head `f8143e01`) raised thirteen
items. The lead rules them; GREEN builds to these where the spec was open. {#red-rulings-lead}

| # | issue | ruling |
|---|---|---|
| C1 | the count: 42 rows (53 REDs, 6 guards), not 37 | accepted as RED wrote them |
| C2 | row 38's `code` leg: a scan anchors on concepts only (`scan.match_concepts`), so no entry point makes a code anchor | **the leg is dropped** from AC-13 and row 38: R10 is the scan's block, and `rmx context`'s text stays P (R10), so the code anchor never arises here; the entity side of the direction table stays pinned by bug-549's test (`tests/test_context.py`, fix-549g) |
| C3 | R4's return form | a dict of the seven keys, as RED pinned |
| C4 | R9's names | as RED pinned: `call_log_get(root, session, tool_use_id)` and `call_log_append(root, session, tool_use_id, text)`, the answer `{text, truncated, length}`, `stm/<session>.calls.log` and `.calls.idx`, `rmx_focus(action="call_text")` and `rmx focus call-text`. GREEN adds the `focus call-text` row to `tests/test_verb_parity.py`'s seeds (not RED's test) |
| C5 | a refused call (row 11) | the ring's `tool` event carries `refused`, holding the reason string as given, whole; the shell path keeps its abandoned park, matched by `tool_use_id` |
| C6 | R10's form and q3's cap | the form as RED pinned (`# legend`, `<code> = <text>`, `#<rank> <id> [<kind>] [@<path>] <cells> n=<cells>`, `# memory` / `# doc` / `# code` blocks, the overflow line last); **`OVERFLOW_LINE_BYTES` = 512** is the lead's number for q3's "own small cap" (L497) |
| C7 | existing tests that pin the P render (`test_scan_prompt_block_order.py`'s older tests, `test_scan_prompt_content_fusion.py`, `test_scan_prompt_dedup.py`, `test_injection_capture.py`, `test_score_injection_blocks.py`, `test_hook_reports.py`, `test_use_observations.py`'s U1 fold tests, `tests/fixtures/injection_score`) | **GREEN moves them to S**: they pin behaviour the approved R10 replaces, and they are not RED's tests. Each changed assertion is listed in GREEN's summary, old line and new |
| C8 | `mod_guard` | as RED pinned (`flags.mod_guard`, `--apply --mod-guard a,b`, the moved entries in `tests/test_hooks.py::_MOVED`) |
| C9 | the TS forms | as RED pinned; `tool.check`'s and the post half's `context` answers (rows 6, 7) have no test and are built to the spec's text |
| C10 | AC-12's heavy real-daemon test; AC-11 and AC-1 share the U1 fixture | accepted |
| C11 | `test_hook_wiring.py::test_every_prompt_hook_command_keeps_its_stderr` edited (`curator status` reported, R8) | accepted: R8 makes it reported (bug-534's fix) |
| C12 | the observe hook registered before 24.5's per-tool hooks | accepted (R2) |
| C13 | AC-7, AC-9 and R7's two timings | AC-7 and AC-9 are the lead's (probes); R7's timings are GREEN's |

RED's slips (a throwaway render probe; a mod sketch in its scratchpad, uncommitted, as red-245
did) touched no test and no store; GREEN does not see the sketch. {#red-rulings-slips}

### The RED list {#red-list}

rel: depends-on -> [[task-24.5-mod-core#red-list]]

Each AC's tests, the file under `mod/tests/` (TS, run by `claude plugin test mod`) or `tests/`
(pytest), and the E line each fails with at `8a027706`. HEAD's `register` (`index.ts:14`) hooks
nothing, so a TS test through the kit fails on its first expected op; with 24.5 merged (RED's
base) 24.5 registers no `prompt.submit`, `turn.complete` or `tool.check` hook and no unfiltered
`tool.call`, so the same lines hold. These are predicted; RED records the exact text. AC-7 and
AC-9 are the lead's (probe records and the engine run); R7's two timings are GREEN's
measurement. {#red-list-lead}

| # | AC | test | E line at HEAD (predicted) |
|---|---|---|---|
| 1 | AC-1 | `context` › the `input` observe resolves before scan, recall or curator is requested | `expected rmx_focus_observe(input) first, received no http.fetch op` |
| 2 | AC-1 | `context` › the three texts are added in order, an empty one omitted, the prompt read from `e.text` | `expected 3 added texts, received the event unchanged` |
| 3 | AC-1 | `context` › each call carries `caller.hook_event` and `prompt_id` `<session>:<n>`, `n` restarting after `/clear` | `no http.fetch op` |
| 4 | AC-1 | `context` › a failed scan leaves the other texts and one line `rmx: prompt.submit: scan unavailable: …` | `expected a ui.log op naming scan, received none` |
| 5 | AC-1 | `tests/test_verb_host_http.py::test_a_push_over_http_writes_one_capture_row_per_verb_and_withholds_a_held_out_item` | `AssertionError: rmx_memory_recall: expected 1 capture row, received 0` |
| 6 | AC-11 | `tests/test_use_observations.py::test_prompt_recall_under_a_mod_caller_writes_the_rows_the_cli_writes` | `AssertionError: hold-out, cue and capture rows differ: cli 1, verb 0` |
| 7 | AC-2, R4 | `tests/test_stm.py::test_a_ring_tool_event_carries_the_builders_fields[shell-read, verb-read, shell-git, verb-git]` | `AssertionError: ring event has no 'origin'` |
| 8 | AC-2, R4 | `tests/test_stm.py::test_a_subagents_call_carries_origin_agent_on_both_transports` | `AssertionError: origin: expected 'agent:a1', received None` |
| 9 | AC-2, R4 | `tests/test_stm.py::test_an_abandoned_line_carries_the_park_records_fields` | `AssertionError: abandoned event has no 'tool_use_id'` |
| 10 | R4 | `tests/test_stm.py::test_tool_event_fields_is_one_public_builder_with_no_shim` (and `instructions.RING_DROPPED_KEYS` is the builder's) | `AttributeError: module 'refmatrix.stm_capture' has no attribute 'tool_event_fields'` |
| 11 | AC-2 | `tests/test_stm.py::test_a_refused_call_is_compared_on_both_transports` | `AssertionError: the verb's tool event does not hold the refusal` |
| 12 | AC-2, R2 | `observe` › every call: `tool-pre` before `next`, `tool` after it with `result`, `tool_use_id`, `agent_id`, the input from the event's keys | `expected rmx_focus_observe(tool-pre) before next, received no http.fetch op` |
| 13 | R2 | `observe` › a call to `mcp__rmx__context` is observed around the mod's answer | `expected rmx_focus_observe(tool) for mcp__rmx__context, received none` |
| 14 | R2 | `observe` › an Edit enqueues its path with `rmx_sync(enqueue)`; a Read does not | `expected an rmx_sync request, received none` |
| 15 | AC-3, d7 | `observe` › each hook returns `next`'s answer while observing it, and a failed observe is queued, never a failed call | `expected rmx_focus_observe around the call, received no http.fetch op` |
| 16 | AC-4 | `stop` › main loop: one `say` with `e.answer`, summarize submitted with deadline 8, then the flush | `expected rmx_focus_observe(say), received no http.fetch op` |
| 17 | AC-4 | `stop` › with `agentId`: the flush only | `expected 1 rmx_sync request, received 0` |
| 18 | AC-12 | `stop` › the flush sends `handoff: true` synchronously, returns on the ack, and `sync_errors` become a line and a status | `expected rmx_sync with handoff, received no request` |
| 19 | AC-12 | `tests/test_sync_fails_loudly.py::test_the_sync_verbs_handoff_acks_and_carries_the_recorded_error` | `AssertionError: expected {'queued': True, …}, received the flush's counts` |
| 20 | AC-12 | `tests/test_modgen.py::test_the_sync_handoff_routes_sync` | `KeyError: 'handoff'` |
| 21 | AC-5 | `rules` › with `rules` recorded, a sidecar hit calls `rmx_rules_fire` with R6's envelope; a miss calls nothing | `expected an rmx_rules_fire request, received none` |
| 22 | AC-5 | `rules` › a deny answers `{decision: "deny", reason}`; a pass returns `next`'s verdict | `expected decision deny, received ENGINE-ANSWERED` |
| 23 | AC-5 | `rules` › a held daemon, a verb error and an abort each give `next(e)`, `failures` + 1, a status and one line | `expected rmx.health.failures 1, received undefined` |
| 24 | AC-6 | `tests/test_hooks.py::test_mod_guard_prefixes_exactly_the_moved_entries_of_the_listed_classes` (through `rmx install-hooks --apply --mod-guard`) | `Error: No such option: --mod-guard` |
| 25 | AC-6 | `tests/test_hooks.py::test_a_guarded_entry_exits_0_on_a_fresh_marker_and_runs_on_a_60s_old_one` | `Error: No such option: --mod-guard` |
| 26 | AC-6 | `tests/test_hooks.py::test_check_is_clean_after_apply_with_the_mod_guard` | `Error: No such option: --mod-guard` |
| 27 | AC-6 | `standdown` › `RMX_MOD_EVENTS` is the recorded `mod_guard` list, set with the marker and refreshed; an unlisted class's work is not done | `expected RMX_MOD_EVENTS "prompt,tool,stop", received no env.set op` |
| 28 | AC-8 | `tests/test_hook_wiring.py::test_no_generated_rmx_command_masks_outside_counted` | `AssertionError: masked outside _counted: scan-prompt, curator status (2), primer, sync --enqueue-only` |
| 29 | AC-8, R8 | `tests/test_hook_wiring.py::test_curator_status_is_reported` | `AssertionError: 'curator status' not in hook_reports.REPORTED` |
| 30 | R1 | `tests/test_verb_actions.py::test_curator_status_answers_the_line_the_hook_prints` | `KeyError: 'text'` |
| 31 | AC-10 | `tests/test_stm.py::test_an_agent_call_under_a_mod_caller_keeps_its_text_in_the_call_log_only` | `AttributeError: module 'refmatrix.stm' has no attribute 'call_log_get'` |
| 32 | AC-10 | `tests/test_stm.py::test_a_70000_byte_prompt_is_cut_to_65536_with_truncated_and_its_length` | `AttributeError: module 'refmatrix.stm' has no attribute 'call_log_get'` |
| 33 | AC-10 | `tests/test_stm.py::test_a_second_tool_pre_for_the_id_appends_nothing` | `AttributeError: module 'refmatrix.stm' has no attribute 'call_log_get'` |
| 34 | AC-10 | `tests/test_stm.py::test_the_get_seeks_by_the_index_past_overwritten_records` | `AttributeError: module 'refmatrix.stm' has no attribute 'call_log_get'` |
| 35 | AC-10 | `tests/test_stm.py::test_call_text_answers_through_the_verb_and_the_cli` | `VerbArgsError: unknown focus action 'call_text'` |
| 36 | AC-10 | `tests/test_stm.py::test_the_call_log_reader_has_one_caller_and_a_planted_second_fails` | `AssertionError: stm.call_log_get: 0 callers in src/, expected 1` |
| 37 | AC-13 | `tests/test_scan_prompt_block_order.py::test_a_symbol_section_is_a_legend_and_labeled_sparse_rows` | `AssertionError: no '# legend' line in the scan text` |
| 38 | AC-13 | `tests/test_scan_prompt_block_order.py::test_the_legend_reads_each_relation_from_the_anchor[concept, code]` | `AssertionError: no '# legend' line in the scan text` |
| 39 | AC-13 | `tests/test_scan_prompt_block_order.py::test_prose_stays_out_of_the_rows_in_a_block_labelled_by_kind` | `AssertionError: no block labelled 'memory', 'doc' or 'code'` |
| 40 | AC-13 | `tests/test_scan_prompt_block_order.py::test_the_stops_count_bytes_and_rows_past_the_budget_are_named_by_id` | `AssertionError: no '+N more' line naming the cut rows` |
| 41 | AC-13 | `tests/test_scan_prompt_block_order.py::test_a_held_out_row_is_withheld_and_the_capture_names_its_span` | `AssertionError: no S row for the held-out item` |
| 42 | R13 gate | `tests/test_mod_gates.py::test_claude_plugin_test_passes_every_ts_test_file` (`TS_TEST_FILES` + `context`, `observe`, `stop`, `rules`, `standdown`) | `AssertionError: claude plugin test ran no context.test.ts` |

{#red-table}

TS rows name the file `mod/tests/<name>.test.ts`. A test that must read a 24.5 module's memory
(the agent map, the sidecar table) runs through `harness()` on `register` imported from
`../src/index.ts`, never on a module the kit loaded (L480 (2)). {#red-ts-note}

Guards, green at HEAD by design (not REDs), each with a planted must-fail case where it is new:
`tests/test_stm.py::test_observe_leaves_the_ring_the_shell_hook_leaves_and_drops_a_duplicate_tool_event`
and `::test_capture_records_spawns_textless` (AC-2's git commit, one event per id, the Agent by
name; RED adds the verb's half to the second);
`tests/test_instruction_dispatch.py::test_rules_fire_verb_returns_the_decision_the_cli_prints_for_every_fixture`,
`tests/test_modgen.py::test_prefilter_table_is_the_bash_sidecars_and_its_cases_agree_with_bash`,
`mod/tests/prefilter.test.ts` and `mod/tests/sidecar.test.ts` (AC-5's parity);
`tests/test_use_observations.py::test_scan_prompt_verb_returns_the_bytes_the_cli_prints_and_pushes_only_as_a_push`
(AC-1's no-`hook_event` half, and the two entry points' equal bytes under R10); and three RED
adds: no `allow` in `mod/src/` (AC-5, a planted `allow` fails it), the shell twin writes no call
log and a prompt-only code word reaches no digest or context (AC-10, each paired with row 31),
and with `rules` not recorded no `rmx_rules_fire` request is made (R6's off state). {#red-guards}
