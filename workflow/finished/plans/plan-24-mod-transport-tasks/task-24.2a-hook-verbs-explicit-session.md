---
gmd: "0.1"
id: task-24.2a-hook-verbs-explicit-session
title: "Task 24.2a: the hook paths the mod takes over become verbs with an explicit session — focus observe, scan-prompt, sync, summarize and the instruction dispatcher; every session-dependent verb takes `session`; a caller context replaces the pid ladder inside the daemon"
tags: [task, plan-24, verbs, hooks, session, mod, telemetry]
metadata:
  node_type: task
  status: approved
  created: 2026-10-20
  updated: 2026-11-29
---

# Task 24.2a: hook verbs with an explicit session {#root}

> Plan: [[plan-24-mod-transport]]
> Status: Approved by the user 2026-11-30 (L365); open items below are build-time gates. The user's answers are applied (L361). Open:
> nothing; R14's class for each write action is settled at build and listed in the summary.
> Re-specified 2026-11-29 ([[#cut]]); the r6 text is at master `0044a4e3`.
> Depends on: [[task-3.7-verb-it-backlog]] (met: `91ddbe0`, 0.81.0); the lean 29.5 merged
> (this task edits `refmatrix/cli/` members).
> Feeds: 24.2 (the host serves these verbs and seeds the caller context), 24.4 (generates from
> the `@verb` fields added here), 24.6 (calls these verbs from the mod).
> Critical path (L357): yes (the `focus hook` body runs inside every capture hook).

rel: part-of -> [[plan-24-mod-transport]]
rel: depends-on -> [[task-3.7-verb-it-backlog]]
rel: depends-on -> [[task-24.1-store-runtime-identity]]
rel: implements -> [[plan-24-mod-transport#goals]]
rel: implements -> [[exploration-claude-code-mod-transport#http-verbs-only]]
rel: derives-from -> [[bsd-plan24-spec-review-cdcfbc3#b1]]
rel: derives-from -> [[spec-alignment-2026-11-26-reports#rows-14-16]]
rel: related-to -> [[task-21.1-context-usage-telemetry]]

## Why {#why}

D3 makes the per-store HTTP socket serve verbs only, and the work 24.6 moves into the mod is
not verbs: `focus hook`, `scan-prompt`, `sync --flush-queue` and `focus summarize --promote`
sit in `LEGACY_UNPAIRED` category `hook`, and `rules fire` is `INTERNAL_CLI`. The verbs that
exist resolve the session through the pid ladder (`telemetry.resolve_event_session` over the
CALLER's process ancestry); inside the daemon that ancestry is launchd's, so every row would
carry `session: null` (ch-bsd b1). G1 is the opposite: the mod knows the session and must be
believed. {#why-lead}

## The census: what becomes a verb {#census}

Only what 24.6's event map moves. Hook plumbing that stays shell stays where it is classified,
with no verb and no stand-down. {#census-lead}

| generated command | becomes | surface |
|---|---|---|
| `focus hook --event input / tool-pre / tool / say` | `rmx_focus_observe` (R3) | engine |
| `scan-prompt` | `rmx_scan_prompt` (R4) | engine |
| `sync --flush-queue`, `sync --enqueue-only` | `rmx_sync` (R6) | engine |
| `focus summarize --promote` | `rmx_focus` action `summarize` (R7) | model |
| `rules fire --event PreToolUse / PostToolUse` | `rmx_rules_fire` (R8) | engine |
| `memory recall --stdin-json` | `rmx_memory_recall(trigger="prompt")` (R9) | model |
| **stay shell, unchanged:** `focus hook --event session-start` and `compact-marker`; `handoff gate / pulled / remind / precompact`; `rules loaded`, `rules fire --event SessionStart / SubagentStart`, `rules replay`, `rules builtin`; `primer --out`; `ingest-gmd --as-memory`; `save-state --precompact` | — | — |

## Decisions {#decisions}

| # | decision | reason |
|---|----------|--------|
| d1 | One `contextvars.ContextVar` `verbs.CALLER` holds `Caller(session, invocation, hook_event, prompt_id, agent_id, in_host)`; `resolve_session_source` reads it after the explicit argument and before the envelope, source `"caller"` | ONE resolver stays THE resolver (bug-109, 21.1 R9); a context var crosses every helper without a new argument through telemetry |
| d2 | With `CALLER.in_host` set, the ladder never runs: a read or write with no session raises `SessionUnresolved`, an event returns `(None, "none")` and records a `host-no-session` miss | the host's ancestry is launchd's; any ladder answer there is a guess |
| d3 | The tool-event verb takes the tool's name, input AND result as data, not an envelope blob; `say` takes `text` | the mod has the real result and the turn's answer |
| d4 | The pid-pointer write stays in the CLI twin (`focus hook` passes the `owner_pid` it computed) | the pointer exists only for callers that cannot name the session |
| d5 | `@verb` gains `surface` ("model" \| "engine"), `writes` (bool, or the set of write actions), `tier` ("store" \| "hub" \| "both"), `deferred`, `timeouts` and `idempotent_by` | the mod registers model tools only, the host never drops a write, the hub serves hub-tier verbs, and 24.4 computes sync or submit per action; all read off the verb, never a side table |
| d6 | Engine verbs are not MCP tools; `mcp.TOOLS` is the model-surface verbs | the model must not call `rmx_focus_observe` |
| d7 | The push says it is a push: with `CALLER.hook_event == "UserPromptSubmit"` the scan and recall verbs do what the CLI emitters do today (31.5's capture row, U1's held-out arm and `cue`, the delivered events). The emitters move from `refmatrix.cli` into the verb layer, one copy | 24.6 d4; a second emitter on the mod path would drift |

## Requirements {#requirements}

1. **R1, the caller context.** `verbs.Caller` (frozen dataclass), `verbs.CALLER:
   ContextVar[Caller | None]`, and `verbs.caller(**fields)` to set and reset it. Resolver
   order: explicit `session` → `CALLER.session` → envelope → the ladder, only when `CALLER` is
   None or not `in_host` (d2). `telemetry.invocation_source()` returns `CALLER.invocation`
   when set; `INVOCATION_SOURCES` gains `"mod"`. {#r1}
2. **R2, explicit session everywhere.** Every verb whose body, or a helper it calls, resolves
   a session declares `session: str | None = None` and passes it down. A given session is used
   verbatim: never validated against a ring, never rewritten. {#r2}
3. **R3, `rmx_focus_observe` (engine, writes).** `(event: Literal["input", "tool-pre", "tool",
   "say"], session: str, *, tool, input, result, tool_use_id, prompt, text, transcript_path,
   agent_id, cwd, owner_pid)`. `session` is REQUIRED. The body is `focus hook`'s body moved
   into `stm` / `verbs` helpers, unchanged in effect: the in-flight park and clear keyed by
   `tool_use_id`, the input snapshot, sweep and record order of 21.1 R9, the git-milestone and
   rationale harvest, U1 D2c's textless tools. **Idempotent by `tool_use_id`:** a `tool` event
   for a call already recorded is dropped and answered `{"recorded": false}`, read from the
   ring so it survives a restart (24.6 d6). {#r3}
4. **R4, `rmx_scan_prompt` (engine, read).** `scan-prompt`'s options as parameters with the
   same defaults (the parity gate checks), `session` required; returns `{"text", "blocks":
   [{"block_id", "block_sha", "text"}], "warnings"}`. What it omits as already delivered is
   decided as the CLI decides it, from the composite's sent marker; d7 applies. {#r4}
5. **R5, removed.** `rmx_primer` is not built: the PRIMER is regenerated by the SessionStart
   shell entry, which is not moved. {#r5}
6. **R6, `rmx_sync` (engine, writes).** `(action: Literal["flush", "enqueue"], *, files, wait
   = False, timeout = None)`. One attempt; busy is `VerbBusyError`, never an in-process
   fallback for `flush`. {#r6}
7. **R7, `rmx_focus` action `summarize`.** `promote`, `global_`, `timeout`; the body of
   `focus summarize`; the CLI command becomes its `CLI_ACTIONS` twin. {#r7}
8. **R8, `rmx_rules_fire` (engine).** `(event: Literal["PreToolUse", "PostToolUse"], session:
   str, envelope: dict)`: `instructions.fire` behind a verb, with the same compiled table,
   `decide`, once-ledger, budget and ledger rows; returns the decision as data (`{"decision":
   "deny" | "ask" | None, "reason", "context", "units"}`). `rmx rules fire` becomes its `calls`
   twin and leaves `INTERNAL_CLI`; its stdout, exit codes and failure counting are unchanged.
   {#r8}
9. **R9, the recall trigger.** `rmx_memory_recall(..., trigger=None, session=None)`;
   `telemetry.recall_channel` reads `trigger` first (`prompt` → `prompt_recall`,
   `session_start` → `session_start`), else today's inference. The CLI's `--stdin-json` passes
   `"prompt"`, `--session-start` passes `"session_start"`. The `precompact` channel has no
   producer since C1 and gets no trigger. {#r9}
10. **R10, the CLI paths become twins and the shell keeps working.** Each command in the
    census maps its envelope to the verb's parameters and calls it, and moves from
    `LEGACY_UNPAIRED` or `INTERNAL_CLI` to `CLI_MAP` / `CLI_ACTIONS` as `calls`. `focus hook`
    and `rules fire` stay one command each: the events that are not moved (`session-start`,
    `compact-marker`; `SessionStart`, `SubagentStart`) keep their CLI bodies, and the path's
    row in the parity maps names them. `primer`, `ingest-gmd` and `grep` stay in
    `LEGACY_UNPAIRED`. The generated hook commands, their output and their exit codes do not
    change in this task. {#r10}
11. **R11, `@verb` fields (d5).** Defaults `surface="model"`, `writes=False`, `tier="store"`,
    `deferred=True`, set explicitly on every verb whose truth differs. `mcp._build_tools`
    keeps `surface == "model"`. {#r11}
12. **R12, the structural gate.** `tests/test_verb_parity.py` gains: (a) every verb whose
    source, or a module-level helper it names, calls the session resolver declares `session`;
    (b) every `writes` verb is classified, checked against the daemon ops its existing test
    reaches; (c) `set(mcp.TOOLS)` equals the model verbs. Each gate plants a must-fail copy.
    {#r12}
13. **R13, timeouts are declared.** `@verb(timeouts=…)`, keyed by action (`"*"` without
    actions; `None` = deliberately unbounded), holds every default bound the body applies;
    bodies read `verbs.verb_timeout(name, action)`; helpers a verb reaches take a required
    keyword `timeout`. The values join `verb_schema()` (24.1 R1). An AST gate fails a numeric
    `timeout=` literal in a verb body and a numeric `timeout` default on a helper reached
    from a verb. {#r13}
14. **R14, `idempotent_by` (for 24.2 d10; L361, Q136 = b).** `@verb` gains `idempotent_by`,
    keyed by action (`"*"` without actions), required for every `writes` action:
    `"transaction"` (a catalog write: 24.2 records its key in the write's own transaction), a
    stored field name (`"tool_use_id"`, `"idempotency_key"`: a ring or JSONL record carries
    it and a duplicate is skipped, answered `{"recorded": false, "replayed": true}`),
    `"natural"` (running it twice leaves the state of running it once: set adds and removes,
    flags, sync enqueue and flush), or `None` (not confirmable). The value joins
    `verb_schema()`. The implementation summary lists every action with its class and the
    reason. {#r14}

## Acceptance criteria {#acceptance}

1. **AC-1 (R1, R2).** With `verbs.caller(session="S1", invocation="mod", in_host=True)` active,
   `$RMX_SESSION=S2` and a pid pointer naming S3: `rmx_context`'s query row and recall events
   carry `session == "S1"` and `invocation == "mod"`. With no session and `in_host=True`:
   `rmx_focus_note` raises `SessionUnresolved`, and one `host-no-session` miss row is written.
   {#ac-1}
2. **AC-2 (R3).** `tool-pre` then `tool` for one `tool_use_id` (a Bash `git commit` and its
   result) leaves the ring the shell path leaves for the same envelope pair, timestamps aside;
   a second `tool` for that id records nothing, also after a daemon restart; `say` with `text`
   records `say`. {#ac-2}
3. **AC-3 (R4, d7).** `rmx_scan_prompt` on a fixture store returns the bytes `scan-prompt
   --format text` prints for the same prompt; under a caller with `hook_event =
   "UserPromptSubmit"` it writes one capture row and withholds a held-out item; with no
   `hook_event` it writes none. {#ac-3}
4. **AC-4 (R6, R7, R9).** `rmx_sync(action="flush")` against a busy test daemon raises
   `VerbBusyError` and opens no catalog file; `summarize` with an explicit session promotes
   that session's digest; `rmx_memory_recall(trigger="prompt", session="S")` under a mod
   caller emits `prompt_recall` events with `invocation="mod"`. {#ac-4}
5. **AC-5 (R8).** For every compiled unit's `fire` and `pass` fixture, `rmx_rules_fire`
   returns the decision `rmx rules fire` prints for the same envelope, and one ledger row is
   written either way. {#ac-5}
6. **AC-6 (R10).** The hook suites pass unchanged, `rmx install-hooks --check` is clean, and
   the parity walk shows the moved paths as twins. {#ac-6}
7. **AC-7 (R11 to R14).** R12's gates and R13's AST gate each fail on their planted copy and
   pass on the tree; every `writes` action has an `idempotent_by` entry; changing a declared
   timeout changes that verb's schema hash. {#ac-7}

## Tests and files {#files}

Tests extend the hook, STM, scan and parity test files; golden comparisons run the CLI twin and
the verb against one fixture store. The busy daemon is a real test daemon held by the lock
fixture, never a patched `call`. {#test-strategy}

| file | change |
|---|---|
| `src/refmatrix/verbs.py` | `Caller`, `CALLER`, the resolver order, `session` parameters, the verbs of R3 to R9, `@verb` fields, the map moves |
| `src/refmatrix/telemetry.py` | `"mod"`; `resolve_event_session(..., session=)`; `recall_channel(trigger=)`; the miss reason |
| `src/refmatrix/stm.py`, `src/refmatrix/instructions.py` | the observe body's helpers; `fire` returning data |
| `refmatrix.cli` (the members holding `focus`, `scan-prompt`, `sync`, `rules`, `memory`) | adapters; the capture and hold-out emitters move out (d7) |
| `src/refmatrix/mcp.py` | model-surface verbs only |

## Cut on 2026-11-29 {#cut}

| r6 item | why it left |
|---|---|
| `session-start`, `reason` events; `mentions`, `row_uuid` | SessionStart is not moved; reasoning capture and result mentions are cut from 24.6 |
| `rmx_primer` (R5) | the PRIMER entry stays shell |
| `skip_block_shas` (R4) | 24.6 d3: the verb decides from its own ledger |
| the `precompact` trigger (R9) | C1 removed the PreCompact recall entry; nothing produces the channel |
| the per-file line citations and the two test files named in r6 | 29.5 moves `cli.py`; a required `timeout` breaks its callers at build time, where they are found by running the suite |

New since r6: R8 (`rmx_rules_fire`), d7 (the capture behind the caller context), and the census
row for the hook plumbing that stays shell (`verbs.INTERNAL_CLI`). {#cut-new}
