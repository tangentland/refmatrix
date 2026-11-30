---
gmd: "0.1"
id: task-1k-compaction-save-state
title: "Task 1k: compaction gets the whole save-state: PreCompact starts the memory bridge; a context-use line at 85% of the auto-compact point asks the lead to run /save-state (no commit, no deploy)"
tags: [task, spec, compaction, save-state, hooks, memory-bridge, process-v2]
metadata:
  node_type: task
  status: drafting
  created: 2026-11-30
  author: ch-architect (Opus 5.5, spec-1k)
---

# Task 1k: compaction gets the whole save-state {#root}

> Feature (process v2), POP row 1k. Rulings L393, L394 (Q161 = a), L388. Builds on C1
> (task-compaction-as-handoff, L195, L200, L203). Subjects: memory; instructions and composition.

rel: implements -> [[ledger-rulings#rulings-table]]
rel: amends -> [[task-compaction-as-handoff#r1]]
rel: depends-on -> [[process-v2#kinds]]
rel: derives-from -> [[c1-ac3-live-compaction-2026-11-24#records]]
rel: related-to -> [[instruction-probes-2026-11-25#verdicts]]

## Evidence (read 2026-11-30, read-only, on copies) {#evidence}

- **Context size** = `input_tokens + cache_creation_input_tokens + cache_read_input_tokens` of the
  newest main-chain `assistant` row whose `message.model` is not `<synthetic>`. Against the
  `compactMetadata.preTokens` of the boundary after it, it trails by 0.1-1% (21 auto boundaries in
  5 of the lead's transcripts, Claude Code 2.1.323 and 2.1.332). Subagent and teammate rows live in
  `<session>/subagents/`, not in the lead's file (40 MB: read only its tail). {#e-usage}
- **The point.** `.claude/settings.local.json` sets `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE=70`, and the
  Bash tool's process sees it (`pct=70`), so the hook processes Claude Code spawns see it too. 16 of
  the 21 boundaries sit at `preTokens` 685,488-691,285 (the last usage before them 681,763-685,695).
  `pct/100 x (W - 20,000)` with W = 1,000,000 gives 686,000: inside the cluster. The window is not
  in the transcript (`model` is `claude-opus-5-5`, no `[1m]`); `preTokens` 739,449 and the C1
  record's 804,345 prove W is 1M for that model here. The other 5 (280,101-629,179) fit a lower
  override at the time; 3 of them come before any 85% crossing, so PreCompact stays the backstop
  for those. {#e-point}
- **Warning time.** At 85% of 686,000 (583,100), 17 of the 20 crossings came 10-103 min (median
  ~33) and 15-71 lead tool calls before compaction. {#e-warning}
- **The bridge on the real memory dir** (the daemon's `ingest-progress` lines, `rmxd.log`): over
  420-460 files, mostly unchanged, a job runs 14-44 s, once 93 s; a manual `save-state` with the
  bridge took 29.0 s (`cli.log`), and PreCompact without it took 0.97 s and 6.5 s. A synchronous
  bridge cannot fit in the 10 s budget, and it would often overrun the entry's 40 s. The
  SessionStart catch-up bridge matches `startup|resume|clear`, not `compact`, so nothing bridges
  after a compaction today. {#e-bridge}

## Decisions {#decisions}

- **D1 The bridge in PreCompact is detached.** {#d1} After the save writes the savestate file,
  PreCompact starts the bridge as a daemon job, the same job `ingest-gmd --as-memory --detach`
  starts, and returns. The detached start becomes one function that both callers use. The
  instruction prints after it. Order: save, bridge start, instruction. The start gets what the
  deadline leaves (2 s floor), inside the entry's 30 s margin. The job outlives the hook. The
  handoff file after compaction is read from disk, so there is no ordering race. Drop `--no-sync`
  from the generated command and replace its "wrong moment" comment with this reason.
- **D2 The bridge's failure is loud and counted.** {#d2} If the start is refused (no daemon,
  busy, an ingest already active, or past the deadline), PreCompact still prints the instruction
  and exits 0, and it:
  - writes one stderr line with the cause and the manual command;
  - appends one `hook_failures.jsonl` row of kind `precompact-bridge`;
  - records the outcome (job id or cause) in the handoffs ledger row `record_precompact_save`
    writes.

  The SessionStart `compact` pointer block adds one line: `memory bridge: job <id> started at
  PreCompact`, or `memory bridge: NOT started: <cause>; run rmx ingest-gmd --as-memory <dir>`.
  A detached job's own failure is out of scope (see `#risks` 1).
- **D3 The trigger is `rmx handoff nudge`.** {#d3} It sits in the handoff group beside `gate`,
  `pulled` and `remind`, and runs on two generated entries: **PostToolUse with no matcher**
  (compaction lands mid-turn, between tool calls, with no prompt) and **UserPromptSubmit** (a turn
  that crossed with no tool call). One `.nudged` marker serves both, so a crossing gives one line.
  PostToolUse replies with `additionalContext` JSON (`instructions._payload`'s shape) and
  UserPromptSubmit with plain stdout. It uses a new hook_budget channel, `compaction_nudge`, of
  512 B, on its own command. Both entries are wrapped in `hooks._counted` (kind `nudge`): exit 0,
  and a failure becomes one row. It never blocks a tool.
- **D4 The threshold** is T = floor(0.85 x pct/100 x (W - 20,000)). {#d4}
  - pct comes from `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` in the hook's environment.
  - W comes from a model table: `claude-opus-5-5` maps to 1,000,000, and any id ending in `[1m]`
    also gets 1,000,000.
  - With no override, or a model that is not in the table, the nudge is **off**. It says so once
    per session, as one counted `nudge-off` row naming the cause, and never guesses a default
    (`#r0` R0-b).
  - It shows no live percentage: the line names the context size and P.
- **D5 Cheap and once per crossing.** {#d5} The command uses a bash fast path in the style of
  `_handoff_cmd`, so Python starts about once per session plus once per crossing, not once per
  tool call. In order, the shell:
  1. exits 0 on an `"agent_id"` in the envelope (a subagent or teammate, bug-307);
  2. exits 0 when `<store>/handoffs/<session>.nudged` exists;
  3. reads T from `<session>.point` (`off` exits 0);
  4. reads the newest usage from the last 256 KiB of `transcript_path`;
  5. exits 0 below T;
  6. otherwise hands the envelope to `rmx handoff nudge`.

  The shell hands over to Python in any case it cannot decide (no `.point` file yet, or a usage
  line its regex does not match), and Python decides. Python checks `agent_id` again, writes
  `.point`, and fires once by writing `.nudged`. PreCompact on the main thread removes both files
  after its save, so the next crossing fires again and a model change mid-session is picked up.
  `/clear` starts a new session id. The two files are pruned with the session's other `handoffs/`
  files.
- **D6 The line, and no commit.** {#d6} One line of 512 B or less:
  `context: <N> of ~<P> tokens before auto-compact: run /save-state now (memory files, the POP,
  handoff.md #active-goal). Triggered run: no commit, no deploy (L394, L388): skip steps 1 and 4,
  run rmx save-state without --commit.`
  The save-state command text (`src/refmatrix/templates/commands/save-state.md`) gets a short
  "Triggered run" paragraph:
  - skip step 1 (commit) and step 4 (deploy);
  - run step 3 without `--commit`;
  - steps 1a and 3a write their files and leave them uncommitted, and the report names them.

  Neither hook runs git or a deploy (bug-320).

## Acceptance (RED's list; extend `tests/test_compaction_handoff.py`) {#acceptance}

Every test runs the **generated** hook command with `/bin/bash -c` on a real envelope, as that
file already does. Store behaviour runs on the sandbox daemon, and a busy store on the lock-hold
fixture. No test patches `ping`, `daemon.call` or the bridge.

- **AC-1** PreCompact starts the bridge job after the save. Stdout is exactly the instruction.
  Once the job finishes, the session's new savestate is a memory row in the sandbox store.
  Mutation: `--no-sync` restored → fails. {#ac-1}
- **AC-2** Bridge start refused (daemon stopped; writer held), parametrized. The checks are:
  - the instruction is still exact and the exit is 0;
  - there is one stderr cause line;
  - there is one `precompact-bridge` row;
  - the ledger records the cause;
  - the hook returns inside a test-sized budget knob.

  Mutation: a swallowed refusal → fails; a synchronous bridge → overruns. {#ac-2}
- **AC-3** The SessionStart `compact` pointer block carries the D2 bridge line in both forms.
  {#ac-3}
- **AC-4** Subagent compaction (`agent_id` in the envelope) starts no job and prints nothing.
  This extends bug-307's case. {#ac-4}
- **AC-5** Nudge once per crossing (parametrized over the PostToolUse and UserPromptSubmit
  envelopes). The transcript fixture's usage row is the **real** row's shape: key order and field
  set from the lead's transcript, numbers only, no prompt text. The sequence is:
  1. below T: no output;
  2. above T: exactly one line, in that event's form;
  3. above T again, on either event: nothing;
  4. the generated PreCompact runs;
  5. above T: one line again.

  Mutation: a `.nudged` write dropped → two lines → fails. {#ac-5}
- **AC-6** The point. With pct 70 and `claude-opus-5-5`, the P the line names lies in 681,763 to
  691,285 (the observed band, `#e-point`). With pct unset or an unknown model: no line ever, and
  one `nudge-off` row per session naming the cause. Mutation: a default pct → fails. {#ac-6}
- **AC-7** An `agent_id` envelope above T gives no line and no marker. Mutation: Python's check
  removed, with the shell's check also removed → fails. {#ac-7}
- **AC-8** A transcript that is missing, or whose tail is garbage, gives no line, exit 0 and one
  `nudge` row. {#ac-8}
- **AC-9** The line names the no-commit, no-deploy rule. A guard on the command template's
  Triggered-run paragraph plants a must-fail copy (rule 5). {#ac-9}
- **AC-10** `install-hooks --apply` then `--check` is clean. The render holds both nudge entries
  and a PreCompact command without `--no-sync`. `hook_budget` imports with `compaction_nudge` on
  its command. This extends `test_installed_hooks_gate_a_cleared_session_and_check_is_clean`.
  {#ac-10}

## Files {#files}

`src/refmatrix/hooks.py` (PreCompact command, the `_nudge_cmd` fast path, two entries);
`src/refmatrix/cli/state_cmds.py` (`_precompact_hook`, `handoff nudge`); `src/refmatrix/handoff.py`
(T, the markers, the ledger field, the pointer line); `src/refmatrix/cli/ingest_cmds.py` (the
detached start becomes a function); `src/refmatrix/hook_budget.py`;
`src/refmatrix/templates/commands/save-state.md`; `docs/INTEGRATION.md` `#hook-events-installed`;
`tests/test_compaction_handoff.py`. {#files-list}

**In flight on the same files** (re-read against master at merge):
- build-1j4 (`test-fold-cull`) edits `tests/test_compaction_handoff.py` (2 lines).
- build-1j edits `tests/test_hooks.py` and the skills.
- I1.g (`task-agent-start-context`, RED at `d1d33de8`) edits `tests/test_hooks_reproducible.py`,
  and its GREEN will edit `hooks.py` and the handoff agent commands.

{#in-flight}

## R0 and risks {#r0}

- **R0-a (the lead, at release, live).** The first live nudge's `.point` records pct, W and P.
  - Go: P is within ±3% of the session's next auto `preTokens`.
  - No-go: fix the table or the formula before the fleet install.

  It does not block the build. {#r0-a}
- **R0-b (optional).** The default point with no override, from one lane sandbox session with no
  override. Until it runs, D4 keeps the nudge off without an override (question Q-a). {#r0-b}

Risks: {#risks}

1. A detached bridge job that fails after PreCompact shows up only in the daemon's job record,
   until the next synchronous bridge (the nudged `/save-state`, or a manual one) reports it.
2. A compaction below T (3 of 21 seen) gets no line; the PreCompact save and bridge cover it.
3. The fast path's regex depends on the usage key order. A miss falls through to Python, so it
   costs time but is never wrong; AC-5's real-shape row pins the order.
4. The table holds one model. A new model is `nudge-off`, counted, until a row is added.
