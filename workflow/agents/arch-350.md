---
gmd: "0.1"
id: agent-brief-arch-350
title: "Brief: arch-350 (ch-architect): the spec of plan-35's 35.0, GMD 0.2, for 0.94.0 (L534)"
tags: [agent-brief, spec, plan-35, gmd]
metadata:
  node_type: brief
  created: 2026-12-07
---

# arch-350: the 35.0 spec, GMD 0.2 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are arch-350, `ch-architect`. **Kind of work:** a task spec (process v2: one page, scaled,
with its RED list). You write no `src/` or test code. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-350`, branch `arch-350`, base master (the
  dispatch names the sha). No test runs.
- **Why now (L534):** the user: "p35 needs to be sooner, we're burning usage quickly". 35.0,
  35.3 and 35.4 move into 0.94.0, built first; the aim is fewer tokens per bookkeeping edit (a
  record or one section is read and replaced, never a whole table or file).
- **The task:** spec [[plan-35-lean-bookkeeping]]'s 35.0 (L523, L524): GMD 0.2's node attributes
  (`key: value` lines on the nearest anchored block), a section's extent with get and set tooling
  in `tools/gmd` (lint on write), a generated-view marker lint checks against its render; every
  addition optional, `gmd: "0.1"` docs stay valid; name GMD's canonical home
  (`~/claude_tools/gmd` vs `docs/gmd/SPEC.md`, which have drifted; `lint.py` is identical). Shape
  it so 35.3 (records and generated views; the five POP readers `handoff.py`, `context.py`,
  `brief.py`, `checks.py`, `scripts/pop-drift.py`) and 35.4 (the section verb) build on it, and
  say what each needs from it in one line.
- **Read:** plan-35 (`#rules`, `#tasks`); L523, L524, L534; `docs/gmd/SPEC.md`,
  `~/claude_tools/gmd/SPEC.md`, `tools/gmd/`; `src/refmatrix/memory_index.py` (the generated
  `MEMORY.md` pattern); the five readers' POP parsing.
- **Artifact:** the spec at `workflow/plans/plan-35-lean-bookkeeping-tasks/task-35.0-gmd-0-2.md`
  on your branch (status `drafting`; the lead approves), its open questions one line each with
  your recommendation; a one-page summary sent to the lead with SendMessage.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never
  export `REFMATRIX_ROOT`; lookups through `scripts/rmx-master` or the read-only `mcp__rmx__*`
  tools; `~/claude_tools/gmd` is read, never written.
- **Orient first:** a memory recall on GMD, plan-35 and lean bookkeeping; context lookups on
  `tools/gmd/lint.py` and `memory_index.py`; name what you found.
- **Time box:** 90 active minutes; report when done or blocked. Retry a no-verdict classifier
  call once, then message the lead and wait.

limits: tool_calls=200 commits=10 lane_runs=1 active_min=90

## Amendments {#amendments}

L550 redo (the user, 2026-12-07: "have them redo them. I'm afraid they are dropping important details"): redo the spec in full, complete and concise; the lead's message has the terms.

limits: tool_calls=450 commits=16 active_min=240

- **A1 (2026-12-07, the lead; L569, Q333 = a): amend 35.0's approved spec so attributes go on
  the edges.** First merge master (`14dc0433` or later) into your branch. The user: "we should
  have atached the attributes to the edges". GMD SPEC §5 already gives a `rel:` line a trailing
  `{...}` for edge attributes; the bridge parses and drops it today (`ingest_gmd.py`, the `_REL_RE`
  match keeps verb and target only). Amend `#d2-attributes` and what builds on it: a record's
  relational fields (`refs`, `release`, an owner or agent, a fix sha, a depends-on) become
  attributed `rel:` edges (`rel: ships-in -> [[...]] {...}`); node attributes keep only intrinsic
  fields (`state`, `next`); lint checks edge attributes as it checks node ones; both parsers read
  them the same way. State what 35.3's records and views and 35.4's section verb change with it.
  The store keeping edge attributes is plan 36's 36.8 (arch-360's ADR decides its shape): agree
  the syntax with arch-360 by SendMessage. Ask the lead where sources are silent or disagree
  (L562); the length is what the work needs (L564). Commit on your branch and report as text; the
  lead reviews it whole before approval.

limits: tool_calls=650 commits=24 lane_runs=1 active_min=360

- **A2 (2026-12-07, the lead; L574):** your five points to arch-360 are settled by L574, which
  takes your recommendations (commit node `commit/<full sha>` with the prefix as alias; an
  explicit `weight=` overrides `_authority`, verbatim string kept; attributes ride pending refs,
  the root mirror, 0.1 duplicates first-line-wins counted, multi-target lines; one rebuild-parity
  script widened by 36.8; colon keys kept as written, `row` for a table row). `sighted-in` takes
  `severity`. arch-360 folds them into ADR 0009 now. Fold them into `#d2-edges-agreed` (the
  pending marks become settled, citing L574), commit, run the GMD gate, and send the final
  report.
