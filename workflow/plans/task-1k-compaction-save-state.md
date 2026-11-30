---
gmd: "0.1"
id: task-1k-compaction-save-state
title: "Task 1k: compaction gets the whole save-state and the whole recall-state: PreCompact starts the memory bridge; a context-use line at 85% of the auto-compact point asks for /save-state (no commit, no deploy); SessionStart on compact, clear and resume pulls one complete recall-state file"
tags: [task, spec, compaction, save-state, recall-state, hooks, memory-bridge, agents, process-v2]
metadata:
  node_type: task
  status: drafting
  created: 2026-11-30
  updated: 2026-11-30
  author: ch-architect (Opus 5.5, spec-1k)
---

# Task 1k: compaction gets the whole save-state and recall-state {#root}

> Feature (process v2), POP row 1k. Rulings L393, L394 (Q161 = a), L395, L388. Builds on C1
> (task-compaction-as-handoff, L195, L200, L203) and the launch ledger (POP row 1c). Subjects:
> memory; instructions and composition.

rel: implements -> [[ledger-rulings#rulings-table]]
rel: amends -> [[task-compaction-as-handoff#r1]]
rel: amends -> [[task-compaction-as-handoff#r3]]
rel: depends-on -> [[process-v2#kinds]]
rel: derives-from -> [[c1-ac3-live-compaction-2026-11-24#records]]
rel: related-to -> [[instruction-probes-2026-11-25#verdicts]]

## Evidence (read 2026-11-30, read-only, on copies) {#evidence}

- **Context size**: add `input_tokens`, `cache_creation_input_tokens` and
  `cache_read_input_tokens` from the newest main-chain `assistant` row whose `message.model` is not
  `<synthetic>`. This sum trails the next boundary's `compactMetadata.preTokens` by 0.1 to 1%.
  That holds across 21 auto boundaries in 5 lead transcripts, on Claude Code 2.1.323 and 2.1.332.
  Subagent and teammate rows are in `<session>/subagents/`, not in the lead's file. The lead's
  file is 40 MB, so the hook reads only its tail. {#e-usage}
- **The auto-compact point.** {#e-point}
  - `.claude/settings.local.json` sets `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE=70`. The Bash tool's
    process sees `pct=70`, and hook processes are spawned by the same parent.
  - 16 of the 21 boundaries have `preTokens` between 685,488 and 691,285.
  - The formula `pct/100 x (W - 20,000)` gives 686,000 for W = 1M, which is inside that band.
  - The transcript does not record the window: `model` is `claude-opus-5-5` with no `[1m]`.
    `preTokens` of 739,449 and 804,345 (C1) show that W is 1M for that model.
  - The other 5 boundaries (280k to 629k) fit a lower override at the time.
- **Warning time.** At 85% of 686,000 (583,100 tokens), 17 of 20 crossings came 10 to 103
  minutes (median ~33) and 15 to 71 tool calls before the compaction. {#e-warning}
- **The bridge cost** comes from `rmxd.log` and `cli.log`. A job over 420 to 460 memory files
  takes 14 to 44 s, once 93 s. A manual save-state with the bridge took 29.0 s; PreCompact without
  it took 0.97 s and 6.5 s. So the bridge cannot fit PreCompact's 10 s budget or its 40 s entry.
  The SessionStart catch-up bridge matches `startup|resume|clear`, so it never runs after a
  compaction. {#e-bridge}
- **The recall side today.** {#e-recall}
  - Handoff files measure 6,755 to 14,207 B since bug-318. `HANDOFF_MAX_BYTES` is 40,000 B, under
    the Read tool's 25k-token cap.
  - `handoff.md`'s `#active-goal` block is 5,005 B.
  - Latencies from `cli.log` (p50 / p90 / max): `recall-state --handoff` 240 / 578 / 3,132 ms;
    `memory recall --session-start` 84 / 304 / 424 ms; `focus context` 25 / 35 / 35 ms.
  - No real `source=resume` envelope is on record. The P3, P5 and P8 evidence keeps hashed key
    shapes only.

## Decisions: the save side (L393, L394) {#decisions}

- **D1 The bridge in PreCompact runs detached.** {#d1}
  - Order: the save writes the savestate file, PreCompact starts the bridge as the same daemon
    job `ingest-gmd --as-memory --detach` starts, then the instruction prints.
  - The detached start becomes one function that both callers use.
  - The start gets what is left of the deadline, with a 2 s floor, inside the entry's 30 s
    margin.
  - The generated command drops `--no-sync`. Its comment changes to the reason above.
- **D2 The bridge start fails loudly and is counted.** {#d2} When the start is refused (no
  daemon, busy, an ingest already active, or past the deadline):
  - the instruction is still exact and PreCompact exits 0;
  - stderr gets one line naming the cause and the manual command;
  - one `hook_failures.jsonl` row of kind `precompact-bridge` is written;
  - the cause is recorded in the handoffs ledger row that `record_precompact_save` writes.

  D9's bridge section of the recall file says which job ran or why none did.
- **D3 The trigger** is `rmx handoff nudge`. {#d3}
  - It runs on two generated entries:
    - **PostToolUse, no matcher**, because compaction lands between tool calls with no prompt;
    - **UserPromptSubmit**, for a turn that crossed the threshold without a tool call.
  - One `.nudged` marker serves both events, so the lead gets one line per crossing.
  - Output: PostToolUse prints `additionalContext` JSON in `instructions._payload`'s shape.
    UserPromptSubmit prints plain stdout.
  - It has its own hook_budget channel, `compaction_nudge`, of 512 B.
  - Both entries run inside `hooks._counted` (kind `nudge`): they exit 0, and a failure becomes
    one row.
- **D4 Threshold.** T = floor(0.85 x pct/100 x (W - 20,000)). {#d4}
  - pct comes from the hook's `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE`.
  - W comes from a model table: `claude-opus-5-5` is 1,000,000, and any id ending in `[1m]` is
    1,000,000.
  - With no override, or a model not in the table, the nudge is **off**. It writes one counted
    `nudge-off` row per session naming the cause, and never guesses (Q-a).
- **D5 A cheap check, and one line per crossing.** {#d5}
  - A bash fast path, like `_handoff_cmd`, exits 0 in these cases:
    - the envelope has an `"agent_id"` (bug-307);
    - `<store>/handoffs/<session>.nudged` exists;
    - `<session>.point` says `off`;
    - the newest usage, read from the last 256 KiB of `transcript_path`, is below the T stored
      in `<session>.point`.
  - Anything else goes to Python: no `.point` file yet, a usage line the regex misses, or a
    usage at or above T. Python checks again, writes `.point`, and fires once by writing
    `.nudged`.
  - PreCompact on the main thread removes both files after its save. That re-arms the trigger
    for the next crossing and picks up a model change.
- **D6 The line, and no commit.** {#d6}
  - The line is at most 512 B: `context: <N> of ~<P> tokens before auto-compact: run
    /save-state now (memory files, the POP, handoff.md #active-goal). Triggered run: no commit,
    no deploy (L394, L388): skip steps 1 and 4, run rmx save-state without --commit.`
  - `src/refmatrix/templates/commands/save-state.md` gets a "Triggered run" paragraph: steps 1a
    and 3a write their files but do not commit them, and the report names those files.
  - Neither hook runs git or a deploy (bug-320).

## Decisions: the recall side (L395) {#decisions-recall}

- **D7 One pull on `compact`, `clear` and `resume`.** {#d7} The `recall-state --handoff` entry's
  matcher becomes `compact|clear|resume`. On `resume` the file is written, its read gate is armed
  and its pointer injected, exactly as on the other two. `startup` keeps its separate entries:
  L395 does not name it, and a startup session has no prior handoff of its own.
- **D8 What folds into the pull.** {#d8}
  - **Folds into the file**, as sections:
    - `memory recall --session-start --k 12 --scope both --pack` (its entry's matcher narrows
      to `startup`);
    - `focus context --top 15` (its `resume` entry is removed).
  - **Stays separate:**
    - the bridge catch-up `ingest-gmd --detach` stays on `startup|resume|clear`. It is a write,
      not content, and an event's hooks run in parallel. On `compact`, D1's PreCompact job is
      the catch-up.
    - the primer, `curator status`, the queue flush, the STM `session-start` and
      `compact-marker` entries, the guardrails compile and the failure report are other
      concerns.
  - Every leg reuses its existing producer. Nothing is computed twice.
- **D9 The file's sections**, in the order the fit keeps them. Each is one block, and a leg that
  fails or overruns becomes a single line in its block naming the cause. {#d9}
  1. **Head.**
     - Session and source.
     - The source rule: after `compact`, *continue the task in progress*; after `clear` or
       `resume`, *report the resume point and wait for direction* (the recall-state command's
       steps 4 and 5).
     - The model's one leg: *run `ListAgents`; an agent it lists is LIVE, whatever its class
       below*.
  2. **Active goal.** Two parts:
     - the transcript `/goal` line (R6);
     - the status file's `{#active-goal}` block, verbatim, with its restore command `/goal
       <text>`. The status file is `handoff.md`, else `workflow/STATUS.md`; if neither exists,
       one line says so. A block over 8,000 B is cut, and the cut names the file and anchor.
  3. **Agents.** One row per open launch-ledger row, plus the save-state parse's leftovers, with:
     - the commits since base (`git -C <clone>`, base = merge-base with the clone's trunk,
       resolved by the existing trunk resolver);
     - the clone's dirty count;
     - the artifact: `<branch>@<tip>`, or the last message to the lead for an agent with no
       clone;
     - the **class**, computed from the ledger activity and git:
       - LIVE = `waiting`, or transcript written after its last idle/stop and within 10 min;
       - NOT-STARTED = no transcript, or no commits, a clean clone and no tool call;
       - DONE = not live, and a message to the lead after its last commit (with a clone: at
         least 1 commit and a clean clone);
       - PARTIAL = everything else.

     Each git call has 2 s, and the section has 10 s. `AGENTS_SECTION_MAX_BYTES` goes to 7,000.
  4. **Git and trunk**, as today.
  5. **Versions.**
     - Daemon state and the daemon's version.
     - Hub state (`hub.status()`) and the hub's version.
     - The latest shipped version, which is the `refmatrix.__version__` of the deployed `rmx`
       running the hook. A running daemon or hub older than that says `restart pending`.
  6. **Bridge.**
     - The newest as-memory job over the memory dir (the daemon's `ingest_gmd_status` op), with
       its state.
     - The memory files modified after that job started.
     - If no job has run since the daemon started, one line says so with that count.
  7. **Anomalies**, as today (the recall-checks included).
  8. **Save-state excerpt.**
  9. **Memories:** the session-start pack, kept to the `session_start` channel's 9,000 B.
  10. **Focus**, at most 1,500 B.
  11. **STM digest**, cut first.
- **D10 Budgets.** {#d10}
  - The **file** stays under `HANDOFF_MAX_BYTES` (40,000 B, under the Read cap). Whole blocks
    are cut from the end of D9's order, and a trailer states each cut. Blocks 1 to 5 are never
    cut.
  - Today's 14.2 KB file plus the new blocks comes to at most ~35 KB.
  - The **pointer** keeps the `recall_state` channel's 9,000 B and adds one line: the source
    rule. The inline fallback for a file that cannot be written is fitted to the same 9,000 B.

## Acceptance (RED's list; extend `tests/test_compaction_handoff.py`) {#acceptance}

How every test runs:
- It runs the **generated** hook command with `/bin/bash -c` on a real envelope.
- Store behaviour runs on the sandbox daemon, and busy behaviour on the lock-hold fixture.
- The hub is faked only as a registered process boundary.
- No test patches `ping`, `daemon.call` or the bridge.

**R0-c, RED's first step**, uses the probe pattern of instruction-probes P8 on a lane slot. It
records one real `SessionStart` envelope for each of `source=resume`, `compact` and `clear`, with
ids and paths replaced and every key and value kept. They go in
`tests/fixtures/handoff_envelopes/`. If a headless `--resume` fires no `resume` event, the lead
records it interactively, as P1b did. {#r0-c}

- **AC-1** PreCompact starts the bridge after the save. Stdout is exactly the instruction. Once
  the job finishes, the new savestate is a memory row. *Mutation:* `--no-sync` restored makes it
  fail. {#ac-1}
- **AC-2** The bridge start is refused, parametrized over "daemon stopped" and "writer held".
  The test checks:
  - the instruction is still exact, and the exit is 0;
  - there is one stderr cause line;
  - there is one `precompact-bridge` row;
  - the ledger records the cause;
  - the hook returns inside a test-sized budget.

  *Mutations:* the refusal swallowed fails; a synchronous bridge overruns. {#ac-2}
- **AC-3** A subagent's compaction (with `agent_id`) starts no job and prints nothing. {#ac-3}
- **AC-4** The nudge fires once per crossing, parametrized over PostToolUse and UserPromptSubmit.
  The transcript's usage row is the **real** row's shape: its key order and field set, numbers
  only.
  - Below T: nothing.
  - Above T: exactly one line, in that event's form.
  - Above T again, on either event: nothing.
  - After the generated PreCompact, above T: one line again.

  *Mutation:* the `.nudged` write dropped gives two lines and fails. {#ac-4}
- **AC-5** With pct 70 and `claude-opus-5-5`, the P in the line lies between 681,763 and 691,285
  (`#e-point`). With no pct, or an unknown model, there is never a line and one `nudge-off` row
  per session. *Mutation:* a default pct fails. {#ac-5}
- **AC-6** An `agent_id` envelope above T gives no line and writes no marker. A missing
  transcript, or one ending in garbage, gives no line, exit 0 and one `nudge` row. {#ac-6}
- **AC-7** The line states the no-commit, no-deploy rule. A guard on the command template's
  Triggered-run paragraph plants a must-fail copy (rule 5). {#ac-7}
- **AC-8** On the real envelope of each of `compact`, `clear` and `resume` (R0-c), parametrized:
  - the file is written and the gate armed;
  - the pointer is injected;
  - the file holds D9's blocks 1 to 11 in order, and its head names `ListAgents`.

  *Mutation:* `resume` dropped from the matcher fails. {#ac-8}
- **AC-9** Continue versus wait. On `compact`, the pointer and the file head say continue. On
  `clear` and `resume` they say report and wait. *Mutation:* the two swapped fails. {#ac-9}
- **AC-10** Per-agent class. A ledger fixture built from `tests/fixtures/agent_ledger/` (the real
  envelopes) points at four temp git clones and transcripts. They classify as DONE, PARTIAL,
  NOT-STARTED and LIVE. Each row shows its commits since base, its dirty count and its artifact.
  A missing clone becomes one cause line. *Mutation:* dirty ignored turns PARTIAL into DONE and
  fails. {#ac-10}
- **AC-11** The active goal block comes from `handoff.md`. It is verbatim, the restore command is
  present, and an oversize block is cut with the cut named. With no status file there is one
  line. {#ac-11}
- **AC-12** Versions and bridge.
  - The sandbox daemon's version and the hub's version (or "hub not running") appear beside the
    shipped version, and an older running version prints `restart pending`.
  - The bridge block names the job and counts the files modified after it.
  - With the daemon down, each block has one cause line.

  {#ac-12}
- **AC-13** Budget.
  - An oversize fixture (a 12 KB goal block, 30 agents, a large digest) stays at or under
    40,000 B.
  - Blocks 1 to 5 are whole, and the cuts are stated in D9's order.
  - The pointer is at most 9,000 B.
  - The memories pack appears **once** on `resume`, not also from a second entry.

  {#ac-13}
- **AC-14** `install-hooks --apply` followed by `--check` is clean. The render holds:
  - both nudge entries;
  - PreCompact without `--no-sync`;
  - `recall-state --handoff` on `compact|clear|resume`;
  - the memory recall on `startup` only;
  - no `focus context` entry.

  `hook_budget` imports with `compaction_nudge`. This extends
  `test_installed_hooks_gate_a_cleared_session_and_check_is_clean`. {#ac-14}

## Files {#files}

- `src/refmatrix/hooks.py`
- `src/refmatrix/cli/state_cmds.py`
- `src/refmatrix/handoff.py`: the recall blocks, T and markers, and the agents rows.
- `src/refmatrix/agent_ledger.py`: the class.
- `src/refmatrix/cli/ingest_cmds.py`: the detached start as a function.
- `src/refmatrix/hook_budget.py`
- `src/refmatrix/templates/commands/save-state.md`
- `src/refmatrix/templates/commands/recall-state.md`: the hook form is the pull, plus steps 4
  and 5 by source.
- `docs/INTEGRATION.md` `#hook-events-installed`
- `tests/test_compaction_handoff.py`
- `tests/fixtures/handoff_envelopes/`

{#files-list}

**In flight on the same files** (re-read against master at merge): {#in-flight}
- build-1j4 (`test-fold-cull`): 2 lines of `tests/test_compaction_handoff.py`.
- build-1j: `tests/test_hooks.py` and the skills, which may include recall-state.
- I1.g (`task-agent-start-context`, RED at `d1d33de8`): `tests/test_hooks_reproducible.py`;
  its GREEN will edit `hooks.py`.
- bug-405 (open): the agents section's order. Its fix lands in D9's block 3 or before it.

## R0 and risks {#r0}

- **R0-a, the lead, at release, live.** The first live `.point` records pct, W and P. *Go* when
  P is within ±3% of that session's next auto `preTokens`; *no-go* means fix the table or the
  formula before the fleet install. It does not block the build. {#r0-a}
- **R0-b, optional.** Measure the default point with no override. D4 keeps the nudge off until
  then (Q-a). {#r0-b}
- **R0-c** is RED's first step (`#r0-c`). It records real envelopes for AC-8. {#r0-c-ref}

Risks: {#risks}

1. A detached bridge job that fails after PreCompact shows only in the daemon's job record. It
   shows in D9's bridge block if the job has ended by the time the file is written, and
   otherwise at the next synchronous bridge.
2. A compaction below T (3 of 21 seen) gets no nudge. PreCompact's save and bridge cover it.
3. The fast path's regex assumes the usage keys stay in one order. A change makes it fall
   through to Python: slower, never wrong. AC-4's real-shape row pins the order.
4. The model table has one row. A new model is `nudge-off` and counted.
5. The class is computed, not observed: DONE does not mean the artifact was accepted. The file
   says so, and `ListAgents` overrides LIVE.
6. The file write on `resume` now waits for up to 12 git checks (bounded at 10 s, with a cause
   line past that). A `resume` with no launch ledger costs what it does today.
