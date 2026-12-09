---
gmd: "0.1"
id: agent-brief-arch-365
title: "Brief: arch-365 (ch-architect): 36.5's spec, the agent-start pack with the split block, and its RED"
tags: [agent-brief, architect, plan-36, i1g, spec]
metadata:
  node_type: brief
  created: 2026-12-08
---

# arch-365: 36.5's spec with the split block {#root}

rel: implements -> [[plan-36-context-exposure#tasks]]
rel: derives-from -> [[plan36-confirm-2026-12-08#decision]]

You are arch-365, `ch-architect`. **Kind of work:** a feature's spec (plan-36's 36.5), and with it
its RED tests if the spec has about 8 RED rows or fewer (L613): you write them, see each fail
for its E line on a lane, and commit spec and tests together. More than about 8 rows: write the
spec only, say so, and the lead dispatches a RED agent. No `src/` change. Read
`.claude/skills/spec-lessons/SKILL.md` and your overlay `ch-architect-local` first. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-365`, branch `arch-365` from master
  (the commit that adds this brief).
- **Read:** the rulings L613-L616 in `workflow/ledgers/rulings.md`; plan-36's `#tasks` (36.5's
  row), `#order`, `#measures`; I1.g's approved spec `workflow/plans/task-agent-start-context.md`
  whole (the pack you re-spec: its D-sections, ACs, early-look ACs and risks); the confirmation
  [[plan36-confirm-2026-12-08]] (`#answer`, `#prereg-arms` for the split block's exact rule,
  `#decision`, `#limits`) and [[plan36-replay-2026-12-07]] `#block`; ADR 0009 and ADR 0007
  `#amend-16`; the pack's code at master (`src/refmatrix/recall_pack.py`, the PreToolUse
  `Agent` step in `hooks.py` and `instructions.py`, the dispatcher I1.g names).

## The rulings the spec carries {#rulings}

1. **The pack (L616 (1)):** 36.5's agent-start pack keeps I1.g's units and primer blocks and
   replaces its recall block with the split block: half by scoped strength, half by unscoped
   BM25, 4 KB in all, built by the rule the confirmation pre-registered (`#prereg-arms`). Any
   change to that rule (the cue, the halves, the dedupe, the order) is a deviation: ask first.
   The cue is the brief plus its named files plus the role's mode (36.5's row).
2. **The live measure (L616 (1)):** after it ships, the delivery is measured live. Say what is
   recorded at delivery, how reach and use are read later and by which surface (36.7's
   `rmx review context` may not exist yet: say what reads it until then), and which release
   report carries it. Reach is not use (the confirmation's `#limits`).
3. **Where it lands:** on I1.g's existing pack, not on 36.4's `select` (not built). Say what
   36.4 must keep when it absorbs this. Builds go into 0.95.0 or later, never 0.94.0 (L549).
4. **The seam for L616 (3):** a structure block that passes meas-struct's replay may join 36.5
   as an event-time block. Name where it would join and what decides it; build nothing for it
   (no placeholder in `src/`).
5. **RED (L613):** each row through the entry point users call (the PreToolUse `Agent` hook or
   `rmx handoff agent`), on real states, faked process boundaries only; each seen failing for
   its E line at your committed sha on a lane (`scripts/lane-mini.sh`, `LANE_GUARDS=0`), the E
   lines in the spec's RED table.

## Artifact and rules {#artifact}

- **Artifact:** the spec `workflow/plans/task-36.5-agent-start-split-block.md` (GMD,
  `metadata.status: drafting`), its tests if L613 applies, `./scripts/lint-gmd.sh` exit 0, all
  committed on your branch. Report once, in your final message: the spec's decisions, the RED
  rows with their E lines (or why a RED agent is needed), and every question for the lead.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never
  export `REFMATRIX_ROOT`. Token-conservative: targeted reads, `scripts/rmx-master` lookups,
  memory recall at `--k 5`, no subagents.
- **Orient first:** a memory recall on I1.g's agent-start pack and plan-36's split block; a
  context lookup on `recall_pack.py`; a registry search on the `memory-session` and
  `budget-latency` families for the pack. Name what you found in the report.
- **Ask (L562)** where your sources are silent or disagree.

limits: tool_calls=250 active_min=180

## Amendments {#amendments}
- **Ruling (2026-12-08, the lead, on your ask 1; the user chose (a), L617; not a round):** 36.5
  IS the agent-start pack. Amend I1.g's spec in place (`workflow/plans/task-agent-start-context.md`:
  the split block replaces D2's block 3 and D4's recall step; D5, D6 and D8 amended to match),
  built as one feature in 0.95.0 or later and measured live after it ships. POP row 3 now
  points at 36.5 (I1.g left row 7). My brief's "on I1.g's existing pack" was wrong: there is
  none. RED is well over 8 rows, so write the spec only, with its RED list (each row's entry
  point, state and expected E line); a RED agent writes the tests. Keep AC-6b, AC-6c and AC-10
  and say where i1g-early-B1 and G1 close.
- **Ruling (2026-12-08, the lead, on your ask 2; not a round):** (a). The strength half uses
  36.1's table and D6's brief mapping, one vocabulary (Q325, L565); `process`, `gmd-docs` and
  the `shared` files read as no area in the strength half, as the replay's HUB_PREFIX did. The
  spec records this as a deviation from the confirmation's `#prereg-arms`, with the re-run as
  its check: meas-struct re-runs the SP arm with 36.1's table in place of `area_of`/cue on the
  89 rows and reports its 4 KB reach beside 32; a drop goes to the lead before 36.5's GREEN
  starts. No new test for it. Name the mechanical gists as a known difference the live measure
  covers, as you proposed.
- **Ruling (2026-12-08, the lead, the user's L619; not a round):** the agent-start recall block's
  budget is a knob, measured at 4 KB and 8 KB: meas-struct pre-registers 8 KB against 4 KB of
  SP and SP-36.1 on the 89 rows. The spec states both values and the rule: 8 KB if it reaches
  more priors at p < 0.05 (paired exact McNemar), else 4 KB; the split stays half and half.
  Say what the pack's other blocks (units, primer) take beside it, so the spawn's total is known.
- **Ruling (2026-12-08, the lead, on your ask 3; not a round):** (a). 36.5 carries the mod's
  half: `envelopeOf` (mod/src/rules.ts) passes the engine's prompt id when the tool.check event
  has one, probed first by GREEN (as P9/P10 did); with none, the mod path pairs on session and
  type, oldest first, and each such `spawned` row says `cause: no-prompt-id`, counted and shown
  by the live measure. A gated or denied call still writes no pack on either path (D4's
  decision-aware step; i1g-early-B1 and G1 stay closed). (b) is out: it brings B1 back. The
  mod change ships with the mod release that carries 36.5; the RED list gets a mod-path row.
- **A1 (2026-12-08, the lead's review of `c7b673e9`, and answers to your five questions):** fold
  these, then report once:
  1. **The teammate probe is a gate (S7).** Nearly every agent here is a named teammate. Make
     S7's probe GREEN's first step with S8: if SubagentStart does not fire for a teammate spawn,
     GREEN stops and the numbers go to the lead before the build continues (the live measure
     would read zero here), as D8 and D10 do.
  2. **B = 8,192 costs the primer.** D5 says the primer becomes its pointer line at every start
     at 8 KB. Say that in D9 6 beside the rule, so the L619 decision is read with its cost (the
     pre-registered test stays the decider), and give AC-4 a case at each B.
  3. **The cue's source is counted.** `selected.counts` records whether the brief file named by
     the prompt was found (36.1 D6 1) and how many hop docs were read, so the live measure can
     tell a prompt-only cue; AC-5 asserts it on a prompt whose brief is missing.
  4. **Your questions:** (1) ADR 0009 `#amend-split`: the lead accepts it at this spec's
     approval; set its status line to `Accepted (the lead, 2026-12-08, at 36.5's spec
     approval)` in this fold. (2) plan-36's 36.5 row and `#order`, the releases row, POP row 3
     and the B1 and G1 records' owner are the lead's, at the merge. (3) Yes: SP-36.1 sets B.
     (4) No registry row for spec lessons: no shipped code reads them wrong; your risk 8's
     hand-off stands, and the lead adds it to plan-36's 36.2 row at the merge. (5) The area
     re-run is meas-struct's (its A1); AC-16 is run by a measurement agent the lead dispatches
     after GREEN from meas-struct's harness: say "a measurement agent (ch-architect) the lead
     dispatches after GREEN".
- **A2 (2026-12-08, the lead, the user's L620: "if we can strongly instruct the agent read the
  primer or have a pretool hook force it we could omit it"):** amend the approved 36.5 spec
  (status back to `drafting` for this change only, then the lead re-approves):
  1. **Probe first:** can the dispatcher's PreToolUse step deliver text at a subagent's first
     tool call, once per `agent_id`, so it cannot be skipped? Read how the existing gates do it
     (the `*-gate` checklist units deny once per context and name the retry; the limits step
     denies a subagent's calls), and whether the engine takes PreToolUse `additionalContext`
     for a subagent (P9/P10's evidence, or a probe like P9's). Name the cheapest form that
     reaches every agent form (foreground, background, fork, teammate) and its cost per spawn
     (a denied first call, or none).
  2. **If it exists:** the primer leaves the start pack and is delivered by that step; the pack
     is units plus the block, so B can be 4, 6 or 8 KB without cutting the primer (D5 and the
     ladder rewritten for it); the strong instruction alone is not enough (an instruction an
     agent may skip is not a delivery), but name it in the unit as well. **If not:** keep the
     primer in the pack, and say what the probe found.
  3. **B:** 4, 6 or 8 KB, set by meas-struct's rule (its A3: the smallest no larger budget beats
     at p < 0.05, on SP-36.1); AC-4 gets a case at each.
  4. Its RED rows, mutations and the probe's place in GREEN's order (beside S7 and S8).
