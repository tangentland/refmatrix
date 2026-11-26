---
gmd: "0.1"
id: agent-brief-bsd-i1c
title: "ch-bsd brief: the one pass on I1.c the first denies (94c6c95e..6a2f837b)"
tags: [agent-brief, ch-bsd, plan-32, i1, instructions, denies]
metadata:
  node_type: brief
  created: 2026-11-26
---

# ch-bsd: I1.c, one pass {#root}

rel: implements -> [[task-I1.c-first-denies]]
rel: depends-on -> [[agent-operating-rules]]

You are ch-bsd for [[task-I1.c-first-denies]], the change's one pass. You follow
[[agent-operating-rules]], with a box of 60 minutes.

- **Branch:** `task-I1.c-first-denies` in `/Volumes/littlebig/refmatrix-green-i1c`, final
  `6a2f837b`.
- **Range:** `94c6c95e..6a2f837b`. `94c6c95e` is the I1.b3 fold state that I1.c is built on, so
  this range is I1.c's own change: RED `c70c6c4a`.., GREEN `37ee67bd`, `74fb96c0`, `3a436946`.
- **Clone:** into `/Volumes/littlebig/refmatrix-bsd-i1c`, and work there. Lane group A is
  registered for it.

{#role}

## Read {#read}

- The spec: D1-D5, AC-1 to AC-11, the risks and the traps.
- ADR 0007 `#contract`, `#layers-l219` and `#r007-q57`.
- [[agent-brief-green-i1c]].
- In the clone:
  - GREEN's summary `workflow/implementation_summaries/task-I1.c-first-denies.md`, including the
    mutation table, the real run and its five flags;
  - RED's notes under `workflow/review-output/`.

{#read-body}

## The builder's claims {#claims}

- The verify set, 30 files at `3a436946`: 1289 passed. 2 failed: the lead's replay record, and
  bug-297, whose E lines match master `29b877fb`.
- 21 of 21 mutants killed.
- The real run through the generated PreToolUse entry gave the 4 denies, the gate, and its
  suppressed retry, with no hook failure.

{#claims-body}

## Check, at least {#check}

1. **Each of the 16 units through the generated command,** in a sandbox project with the dev rmx
   on the clone's `src`.
   - Does it deny the violation and pass its near-misses?
   - Is the text the rule plus an `Instead:` line?
   - Check each envelope shape: main, subagent and teammate.
2. **Over- and under-match on real command shapes:**
   - `git -C`, `cd X &&`, `--root`, `REFMATRIX_ROOT=` as an assignment and as an export;
   - JSON-escaped and multi-line commands;
   - MultiEdit `edits[*]`;
   - relative `file_path` against the envelope's `cwd`;
   - a directory that does not exist yet (D3, T3, T4).
3. **A deny has no escape hatch.** Find any unit whose false positive would block routine work,
   meaning a command the lead or an agent runs many times a day. Name the command.
4. **The `practice/tdd` pack** (`37ee67bd`): `commit-before-mutation`, `no-skipped-groups` and
   `test-output-to-file` against the rules they replace (R047, R048, R056).
5. **Your own mutants on the `src/` change** (`instructions.py`: `file_target`, `_key_values`,
   `_input_matches`, `effective_targets`), beyond GREEN's 21. Each runs only against its killing
   test's file.

**Already ruled or the lead's, so do not report them:**
- The 30-day replay (AC-7, AC-11). The lead is running it on a copy of the ring.
- GREEN's flag 1, where a `git` read outside a repo is counted as a dispatcher failure. The lead
  folds it: "not a git repository" reads as not applicable, and every other git failure stays
  counted.
- You may rate flags 2-5 if your evidence changes them.

{#check-body}

## Rules {#rules}

- Every live store is read-only to you. Use `scripts/rmx-master` read verbs and the MCP tools.
- Never `find /`, never export `REFMATRIX_ROOT`, never push.
- Run tests only through `/Users/tholley/claude_tools/refmatrix/scripts/lane-local.sh`. That
  means at most 3 runs in flight, a deadline on every wait, and a committed sha.
- Return the report as text by `SendMessage` to the lead: a verdict (GO or DIRTY, with counts),
  the findings by level, and an OPEN.md row for each BULLSHIT, GATE and handed-off SKETCHY.

{#rules-body}
