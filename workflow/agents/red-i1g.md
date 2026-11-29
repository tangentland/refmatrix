---
gmd: "0.1"
id: agent-brief-red-i1g
title: "Brief: red-i1g, RED for task I1.g (agent-start context: the SubagentStart dispatcher entry), after I1.v"
tags: [agent-brief, red, plan-32, i1g, subagents, hooks, instructions]
metadata:
  node_type: brief
  created: 2026-11-29
---

# RED: I1.g, agent-start context {#root}

rel: implements -> [[task-agent-start-context#acceptance]]
rel: depends-on -> [[agent-brief-red-wave-1126]]
rel: depends-on -> [[task-I1.b0-probes#verdicts]]

You are red-i1g. I1.g is **large**: hook output is a shared path (ORCHESTRATION `#task`; the spec's
header says the same), so RED and GREEN are separate hands. You write tests only, with mutation
rows, and change nothing in `src/`, `scripts/`, `.claude/` or `src/refmatrix/templates/`. I1.g is
an instruction-chain task: it starts only after I1.v (`fix-i1v`) has merged, and no other
instruction task is in flight beside it (L337 (3)). {#lead}

## Where {#where}

- **Clone:** `/Volumes/littlebig/refmatrix-red-i1g`, branch `task-I1.g-agent-start-red`, base
  `1ff42a00` (master with I1.v merged). The clone's name gives it lane group A (L337 (5)).
- **Commits:** on that branch only. Never write in the dev tree or in another clone.
- **Merging master in:** use `scripts/merge-master.sh <clone>` (V1). It regenerates
  `.claude/rmx-instructions.json` and its prefilter instead of hand-merging them.

{#where-body}

## Read first {#read}

- The spec, whole: `workflow/plans/task-agent-start-context.md` (D1-D8, AC-1 to AC-10, M1-M13,
  `#files`, `#risks`).
- [[agent-brief-red-wave-1126]] `#tests`, `#mutations` (the L277 pass) and `#where`. They apply here.
- ADR 0007 `#contract`, `#ledger-writers` and `#amend-8` (`docs/adr/0007-instruction-architecture.md`).
- The probe verdicts: `workflow/measurements/instruction-probes.md` (the P3, P9, P11 rows) and
  [[task-I1.b0-probes#verdicts]].
- The code the tests drive:
  - `src/refmatrix/instructions.py`: the dispatcher behind `rmx rules fire` (I1.b3), the
    overflow rule, the ledger rows, `_check_probes`;
  - `src/refmatrix/hooks.py` and `src/refmatrix/hook_budget.py`: the entries and the channels;
  - `src/refmatrix/stm.py`'s `.emitted` dir, where D4's `spawns/` lives;
  - `tests/test_instruction_dispatch.py` and `tests/instruction_units_support.py`: the fixtures
    the ACs extend.

{#read-body}

## Rulings you need {#rulings}

- **L226:** I1.g is pulled in from post-mod as queue row I1.g. It installs at window 2, after I1.d,
  I1.e and I1.g.
- **L240 (the I1.b0 verdicts):**
  - P9: SubagentStart has no task prompt; it is in the parent's PreToolUse on `Agent`
    (`tool_input.prompt`, `tool_input.subagent_type`), and injected context reaches the subagent
    in foreground, background and fork.
  - P11: a `skills:` preload delivers the body in foreground and background; forks have no list.
  - P3: `loaded` rows per context; a subagent's loads carry `agent_id`.
  - The teammate forms of P3, P9 and P11 are not observable.
- **L248:** I1.g approved; ADR 0007 `#amend-8` accepted. A SubagentStart inject is not gated on P1
  (P9), and the brief's recall is made at the parent's PreToolUse on `Agent`, bounded at 3 s.
- **L284:** P1b holds and context mode is built; I1.v turns `CONTEXT_VERIFIED` and
  `ASK_VERIFIED` on. **On master they are now `True`** (`instructions.py:62,67`). See
  [[#stale]] for what that does to D3, AC-8 and M12.
- **L336:** generated `<role>-local` overlay skills are listed only by their own role. D6's
  `preloaded` rows therefore include the overlay skill in a composed tree (this tree is composed).
- **L337:**
  - only BULLSHIT and GATE hold a merge;
  - you may update an expectation a rebase made stale without a ruling, quoting the E line
    before and after;
  - you may log a flake or an incidental defect yourself as bug-378 or bug-379.

{#rulings-body}

## Stale at master, ruled by the lead (L340) {#stale}

Since I1.v (`1ff42a00`), `_check_probes` refuses nothing: a `context` inject with no `fallback`
compiles on every event. **L340 rules:** write AC-8 as "a SubagentStart `context` inject with no
fallback compiles and is delivered"; drop AC-8's PreToolUse refusal half and mutation M12 (it
mutates a refusal that no longer exists); D3's special case is recorded as moot in your notes.
Risk 8's hand-off is done (this tree is composed, `21368f52`), so the `preloaded` rows are
testable, overlay skills included. {#stale-body}

## Hard rules {#hard-rules}

- **Shared files:** this task's GREEN edits `src/refmatrix/instructions.py`, `hooks.py`,
  `hook_budget.py`, the generated `.claude/rmx-instructions.json` and its prefilter,
  `.claude/triggers/` and `src/refmatrix/templates/triggers/`. You edit
  `tests/test_instruction_dispatch.py`, `tests/test_instruction_units.py`,
  `tests/test_hooks_reproducible.py` and `tests/instruction_units_support.py`. No other
  instruction-chain task (I1.f, I1.h, I1.i, H1.c2, H1.d, a checks unit from 29.1) runs beside
  this one.
- **Through the entry point:** every AC fires the generated PreToolUse and SubagentStart commands
  by `/bin/bash -c` with the envelope on stdin, in a sandbox project with a sandbox daemon and a
  seeded memory. The payload builder may be called directly only in addition.
- **Real states:**
  - busy (AC-7) runs on C2's held-writer fixture;
  - down (AC-3) runs with no daemon;
  - the 120 s reap (AC-6) uses a clock knob, never a real wait.
- **Read-only against every live store:**
  - lookups through `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` read verbs or the
    read-only MCP tools;
  - never export `REFMATRIX_ROOT`;
  - never search from `/`.
- **Lanes:**
  - the mini first (`scripts/lane-mini.sh`), then local group A;
  - at most 2 runs at a time, on AC power, committed shas only;
  - never slot 7.
- **Seen failing:** every new test fails at your RED commit for the reason its AC names; quote the
  E line. A test that passes at HEAD is not RED.

{#hard-rules-body}

## Orient first {#orient}

Before writing a test, name what each of these found in your notes:
- run `rmx-master memory recall "subagent start context recall spawn pack"`;
- run `rmx-master context` on `rules fire`, `_check_probes`, `hook_budget` and `emitted_dir`;
- search `workflow/bug_registry.md` on the families `generated-config` and `budget-latency`, and
  on "SubagentStart", "spawn" and "agent_id".

{#orient-body}

## Artifact and report {#artifact}

- RED commits on your branch, plus `workflow/review-output/i1g-red-notes.md`, force-added:
  - the E-line table, one row per AC;
  - the mutation table: each of M1-M13 named with its killing test, and every "none" given a case
    or flagged;
  - the traps you found.
- Note there that AC-9 (real agents) is GREEN's and the lead's. P9's harness exists only in
  `rmxtest1:~/agents/probes-b0/` (uncommitted).
- Report to the lead as text by `SendMessage`: head sha, tally, E lines, open items.
- **Box:** 120 minutes from dispatch. Report when done or as soon as you are blocked.

{#artifact-body}
