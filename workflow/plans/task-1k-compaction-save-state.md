---
gmd: "0.1"
id: task-1k-compaction-save-state
title: "Task 1k: compaction gets the whole save-state and the whole recall-state"
tags: [task, spec, compaction, save-state, recall-state, hooks, memory-bridge, process-v2]
metadata:
  node_type: task
  status: approved
  created: 2026-11-30
  updated: 2026-11-30
  author: ch-architect (Opus 5.5, spec-1k)
---

# Task 1k: compaction gets the whole save-state and recall-state {#root}

> Feature (process v2), POP row 1k. L393, L394 (Q161 = a), L395, L396 (Q162-Q164), L388; builds
> on C1 (L195, L200, L203) and the launch ledger (row 1c).

rel: implements -> [[ledger-rulings#rulings-table]]
rel: amends -> [[task-compaction-as-handoff#r1]]
rel: amends -> [[task-compaction-as-handoff#r3]]
rel: depends-on -> [[process-v2#kinds]]
rel: derives-from -> [[1k-compaction-evidence#root]]

## Decisions: save side {#decisions}

- **D1** PreCompact: save, then the bridge started as a detached daemon job (one function, shared
  with `ingest-gmd --detach`; deadline remainder, 2 s floor), then the instruction. `--no-sync`
  drops: the bridge takes 14-93 s ([[1k-compaction-evidence#bridge]]); it finishes after
  compaction (L396 (3)). {#d1}
- **D2** A refused start (no daemon, busy, active ingest, past deadline): instruction exact, exit
  0, one stderr cause line, one `precompact-bridge` row, the cause in the handoffs ledger and
  one line in the post-compaction pointer (L396 (3)). {#d2}
- **D3** `rmx handoff nudge` on PostToolUse (no matcher) and UserPromptSubmit, one `.nudged`
  marker; JSON `additionalContext` / stdout; channel `compaction_nudge` 512 B; `hooks._counted`. {#d3}
- **D4** W from a table (`claude-opus-5-5`, any `[1m]` = 1M). With `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE`
  set, T = floor(0.85 x pct/100 x (W - 20,000)); without it, T = floor(0.85 x W) (L396 (1)).
  Unknown W: off, one counted `nudge-off` row per session. `.point` records the rule used. {#d4}
- **D5** Bash fast path (`_handoff_cmd` style) exits 0 on `agent_id`, `.nudged`, `.point` = off,
  or tail usage < T; else Python writes `.point` / `.nudged`. Main-thread PreCompact removes both. {#d5}
- **D6** The line (≤ 512 B) names N and P: run /save-state now, no commit, no deploy (skip steps
  1 and 4, no `--commit`); save-state.md gets a "Triggered run" paragraph. No hook runs git. {#d6}

## Decisions: recall side (L395) {#decisions-recall}

- **D7** `recall-state --handoff` matches `compact|clear|resume`; on `resume` the file, read gate
  and pointer work as today: `resume` arms the read gate (L396 (2)). `startup` unchanged. {#d7}
- **D8** Folded into the file: the `memory recall --session-start` pack (entry narrows to
  `startup`) and `focus context` (its `resume` entry goes). Separate: the bridge catch-up (a
  write; on `compact`, D1 is it), primer, curator, flush, STM markers, guardrails, failure report. {#d8}
- **D9** Blocks in keep order; a failed leg is one cause line in its block. {#d9}
  1. Head: session, source; continue after `compact`, report and wait after `clear`/`resume`;
     `ListAgents` is the model's one leg and overrides LIVE.
  2. Goal: the transcript `/goal` line, then `handoff.md` (else `workflow/STATUS.md`)
     `{#active-goal}` verbatim with its restore command, cut at 8,000 B.
  3. Agents per ledger row: commits since merge-base with trunk, dirty count, artifact
     (`branch@tip` or last message), class. LIVE = waiting or written ≤ 10 min after last idle;
     NOT-STARTED = no transcript, or no commits, clean, no tool call; DONE = not live, a
     message to the lead after the last commit (clean if a clone); else PARTIAL. 2 s per git
     call, 10 s per block, 7,000 B.
  4. Git and trunk. 5. Versions: daemon and hub state and version vs the hook's own `rmx`
     version (`restart pending` when behind). 6. Bridge: newest as-memory job
     (`ingest_gmd_status`), memory files modified after it. 7. Anomalies. 8. Save-state
     excerpt. 9. Memories (9,000 B). 10. Focus (1,500 B). 11. STM digest.
- **D10** File ≤ 40,000 B (`HANDOFF_MAX_BYTES`): whole blocks cut from the end, cuts stated,
  blocks 1-5 never cut. Pointer keeps 9,000 B plus the source-rule line. {#d10}

## Acceptance: RED extends `tests/test_compaction_handoff.py` {#acceptance}

Generated commands via `/bin/bash -c` on real envelopes; sandbox daemon / lock-hold fixture; hub
faked only as a registered boundary; no patched `ping`, `daemon.call` or bridge. **R0-c, RED's
first step:** record real SessionStart envelopes (`resume`, `compact`, `clear`) on a lane slot,
P8-style, into `tests/fixtures/handoff_envelopes/`; the lead records `resume` interactively (P1b)
if headless does not fire it. {#r0-c}

- **AC-1** Bridge job starts after the save; stdout the exact instruction; new savestate becomes
  a memory row. *Mutation:* `--no-sync` restored. {#ac-1}
- **AC-2** Refused start (daemon stopped / writer held): exact instruction, exit 0, cause line,
  row, ledger cause, the cause line in the next `compact` pointer, inside the test budget.
  *Mutations:* refusal swallowed; synchronous bridge. {#ac-2}
- **AC-3** Subagent compaction: no job, no output. {#ac-3}
- **AC-4** Real-shape usage row, PostToolUse and UserPromptSubmit: below T nothing; above T one
  line, then nothing; after PreCompact one line again. *Mutation:* no `.nudged` write. {#ac-4}
- **AC-5** Parametrized: pct 70 + `claude-opus-5-5` → P in 681,763-691,285; no pct +
  `claude-opus-5-5` → T = 850,000 (fires at 850,000, not at 849,999); unknown model → no line,
  one `nudge-off` row. *Mutations:* the override ignored; a guessed window. {#ac-5}
- **AC-6** `agent_id`: no line, no marker; missing or garbage transcript: no line, exit 0, one
  `nudge` row. {#ac-6}
- **AC-7** The line says no commit, no deploy; template-paragraph guard with a planted must-fail. {#ac-7}
- **AC-8** Real `compact` / `clear` / `resume` envelopes: file, gate armed (then a non-Read call
  denied), pointer, blocks 1-11 in order, `ListAgents` named. *Mutation:* `resume` dropped from
  the matcher. {#ac-8}
- **AC-9** `compact` says continue; `clear` / `resume` say report and wait. *Mutation:* swapped. {#ac-9}
- **AC-10** Four temp clones over `tests/fixtures/agent_ledger/`-built rows classify DONE,
  PARTIAL, NOT-STARTED, LIVE with commits, dirty, artifact; missing clone = cause line.
  *Mutation:* dirty ignored. {#ac-10}
- **AC-11** Goal block verbatim with restore command; oversize cut named; no status file = one
  line. {#ac-11}
- **AC-12** Daemon and hub versions vs shipped, `restart pending` when behind; bridge job and
  modified count; daemon down = cause lines. {#ac-12}
- **AC-13** Oversize fixture ≤ 40,000 B, blocks 1-5 whole; pointer ≤ 9,000 B; memories once on
  `resume`. {#ac-13}
- **AC-14** `install-hooks --apply` then `--check` clean: both nudge entries, no `--no-sync`, the
  three-source matcher, recall on `startup` only, no focus entry, `compaction_nudge` imports. {#ac-14}

## Files and overlap {#files}

`src/refmatrix/hooks.py`, `cli/state_cmds.py`, `handoff.py`, `agent_ledger.py`,
`cli/ingest_cmds.py`, `hook_budget.py`; `templates/commands/save-state.md`, `recall-state.md`;
`docs/INTEGRATION.md`; `tests/test_compaction_handoff.py`, `tests/fixtures/handoff_envelopes/`.
In flight: build-1j4 (`test_compaction_handoff.py`), build-1j (`test_hooks.py`, skills), I1.g
(`test_hooks_reproducible.py`, then `hooks.py`), bug-405 (agents block order). {#files-list}

## R0 and risks {#r0}

- **R0-a** (lead, release): live `.point` P within ±3% of the next `preTokens`, else fix the
  table before the fleet install. **R0-b** (optional): Claude Code's default point with no
  override, to see whether 85% of W comes before it (risk 4). {#r0-ab}

Risks: {#risks}

1. A detached bridge failure shows only in D9 block 6 or at the next synchronous bridge.
2. Compactions below T (3 of 21 seen) get no nudge; PreCompact covers them.
3. A usage key-order change makes the fast path fall through to Python: slower, never wrong.
4. One model row (any other is `nudge-off`, counted); with no override, a default point below 85% of W gives no nudge.
5. The agent class is computed, not observed; `ListAgents` overrides LIVE.
6. `resume` adds up to 10 s of git checks.
