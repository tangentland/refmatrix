---
gmd: "0.1"
id: agent-brief-chg-rounds
title: "Brief: chg-rounds (ch-builder, a change): the limits hook enforces L612's 4-round cap"
tags: [agent-brief, change, agent-limits, 0.94.0, l612]
metadata:
  node_type: brief
  created: 2026-12-08
---

# chg-rounds: enforce the 4-round cap in the limits hook {#root}

You are chg-rounds, `ch-builder`. **Kind of work:** a change, one agent, no red run (the user
asked for it, 2026-12-08: "yes, add the hook to enforce it"; ruling L612 in
`workflow/ledgers/rulings.md`). `agent_limits.py` was chg-lc's this release; chg-lc reached its
round cap, so you take the area from its brief lineage: read
`workflow/implementation_summaries/fix-g8.md` and `chg-l610-limits.md` first. Read
`.claude/skills/self-audit/SKILL.md` and your overlay. {#lead}

- **Where:** this clone, branch `chg-rounds` from master `c69dec48`. Summary
  `workflow/implementation_summaries/chg-rounds.md`, `kind: change`.
- **The change (`src/refmatrix/agent_limits.py`, the PreToolUse limits step):**
  1. The agent's rounds are 1 (the dispatch) plus each work amendment in its brief: a line
     `- **A<n>` (any `n`) below `## Amendments {#amendments}`, outside a code fence. Any other
     amendment label (`Raise`, `Ruling`, `Correction`) is no round.
  2. At more than 4 rounds, every tool but `SendMessage` is denied, as at any limit, with one
     reason line: the round count, that L612 caps an agent at 4 rounds, and "report what is
     done and stop; the lead gives new work to a fresh agent from your brief". It is said once,
     recorded as a stop row like the other limits, and shown by `utilization.py` (its limit
     line and stop alert name `rounds`).
  3. A brief the hook cannot read keeps today's behaviour; a brief with no `## Amendments` is
     round 1.
  Leave the brief skill's text to chg-texts (it writes L612's labelling rule there); keep the
  hook's wording in step with "A<n> is a round, Raise/Ruling/Correction are not".
- **Tests:** extend `tests/test_agent_limits.py`, through the PreToolUse dispatch for an agent
  whose brief holds the lines: dispatch plus 3 `A<n>` (4 rounds) is allowed; a 4th `A<n>`
  (5 rounds) denies an Edit and a Bash call and allows SendMessage; `Raise` entries do not
  count; a fenced `- **A9` does not count; and `utilization.py snapshot` names the stop. One
  must-fail plant per rule (count raises as rounds; deny at 4). Earlier runs
  `LANE_GUARDS=0`; the final run carries the guards (L609), in the background, watched in the
  turn.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never
  export `REFMATRIX_ROOT`. Token-conservative. Your commit check may say `gmd-lint could not
  run` (bug-631): run `./scripts/lint-gmd.sh` yourself.
- **Orient first:** a memory recall on agent limits and the round cap; a context lookup on
  `parse_brief_limits` and `Step`. Name what you found.
- **Ask (L562)** where a choice is not yours. Report once, in your final message.

limits: tool_calls=500 commits=60 lane_runs=60 active_min=300

## Amendments {#amendments}
