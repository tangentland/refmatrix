---
gmd: "0.1"
id: impl-chg-rounds
title: "chg-rounds: the limits hook enforces L612's 4-round cap"
tags: [implementation-summary, agent-limits, change, l612]
metadata:
  node_type: implementation-summary
  status: complete
  kind: change
  created: 2026-12-08
---

# chg-rounds {#root}

rel: implements -> [[agent-brief-chg-rounds#lead]]

kind: change

L612 (the user, 2026-12-08: "yes, add the hook to enforce it"): an agent gets at most 4 rounds.
One agent, no red run. Branch `chg-rounds` from master `c69dec48` (brief `27e346fb`); change
`a0d52c6f`. {#lead}

## What changed {#changed}

- `src/refmatrix/agent_limits.py`: `count_rounds(text)` is 1 (the dispatch) plus each column-0
  line matching `^- \*\*A[0-9]` below the first `## Amendments` heading, outside a code fence; a
  `Raise`, `Ruling` or `Correction` entry is no round, and a brief with no `## Amendments` is
  round 1. `resolve` sets `Resolved.rounds` from the brief it read; a brief it cannot read keeps
  today's behaviour (degraded, the call allowed, rounds 1). `Step.begin` checks
  `rounds > MAX_ROUNDS` (4) before the `KEYS` limits, since no `limits:` line lifts it; past it
  every tool but `SendMessage` is denied with `_rounds_reason`, one line: `rounds n/4`, "L612
  caps an agent at 4 rounds (the dispatch and each `- **A<n>` amendment; a Raise, Ruling or
  Correction is no round)", "Report what is done and stop, the first line "LIMIT rounds n/4";
  the lead gives new work to a fresh agent from your brief". No raise request.
- The stop row: `{t, stop: "rounds", n, max: 4}` at the first deny, `{t, denied}` after it, as
  at any limit. One change to the rule shared by all limits: a new `stop` row is written when the
  limit differs from the current stop's (`prev.get("stop") != at`), so an agent stopped at
  `tool_calls` and then given an `A<n>` is seen stopping again, at `rounds`, by the watch.
- `scripts/utilization.py`: each agent's `counts` and `limits` carry `rounds` (r and 4); the
  limit line is `limit <name>: calls a/b active g/h min rounds r/4[, stopped …]`; an agent on
  its 4th round is shown as near; the stop alert names `rounds` with its count and cites L612.
- `docs/INTEGRATION.md` `#agent-run-limits`: one paragraph on the cap. The brief skill's text is
  chg-texts' (brief); the hook's wording keeps "A<n> is a round, Raise/Ruling/Correction are not".

{#changed-body}

## Census {#census}

Every reader of a brief's amendments, the limits and the stop rows, before the change:

- `agent_limits`: `parse_brief_limits` (limits lines only; untouched), `resolve` (now also
  counts rounds), `Step.begin` (the deny), `stopped_state` (reads any `stop` name), the near
  notice and `HOLD_LINE` (iterate `KEYS`; `rounds` is not a key, so `limits: rounds=N` stays a
  problem, never a raise).
- `scripts/utilization.py`: `agent_limits_state`, `limit_line`, `limit_stop_alerts`.
- `scripts/stats-limits-review.py`: bands per `KEYS` key; a `rounds` stop is listed under
  "stopped agents" as `rounds 5/4`, not banded (a fixed cap has no band).
- The lead's dispatch hold (`hold_reason`) reads only the `limits:` line; L612's count before a
  new assignment is the lead's (the ruling), now backed by the deny.

{#census-body}

## Tests {#tests}

`tests/test_agent_limits.py::test_past_four_rounds_every_call_but_sendmessage_is_denied`,
through the generated PreToolUse dispatcher in a sandbox project, five cases: `three-a` (4
rounds: Edit and Bash pass, counted), `four-a` (5 rounds: Edit and Bash denied with the one-line
reason, one `rounds` stop row then one `denied` row, nothing counted, `SendMessage` passes,
`utilization.py snapshot` prints `limit rounds-four-a: calls 0/400 active 0/180 min rounds 5/4,
stopped rounds since …, denied 1`), `raises-not-rounds` (Raise with its `limits:` line, Ruling,
Correction among 3 `A<n>`: passes), `fenced-a9` (passes), `six-a-and-a-raise` (7 rounds). The
snapshot test's two line patterns gain `rounds 1/4`.

Runs:

- `rounds-r1` at `a0d52c6f` (lane-local, `LANE_GUARDS=0`), `tests/test_agent_limits.py`: 87 passed in
  134.22 s, exit 0 (`workflow/review-output/rounds-r1.log`, gitignored).
- Plants (each its own commit on a side branch, the new test only, `LANE_GUARDS=0`):
  - mutant a `6882f540` (`chg-rounds-mut-a`): `_ROUND_RE = r"^- \*\*"`, every entry a round:
    killed, 2 failed 3 passed (`rounds-mut-a.log`): `[raises-not-rounds]` E `Edit at 4 rounds or
    fewer: blocked: … rounds 7/4`, and `[six-a-and-a-raise]` (8/4 for 7/4).
  - mutant b `9145f3e6` (`chg-rounds-mut-b`): `rounds >= MAX_ROUNDS`, deny at 4: killed, 3
    failed 2 passed (`rounds-mut-b.log`): `[three-a]`, `[raises-not-rounds]`, `[fenced-a9]`, each E
    `Edit at 4 rounds or fewer: blocked: … rounds 4/4`.
- `rounds-guards` at `02049416` (lane-local, the repo guards on by default: the final run,
  L609), `tests/test_agent_limits.py` plus the guards: 1009 passed, 1 xfailed in 977.70 s,
  exit 0 (`workflow/review-output/rounds-guards.log`, gitignored).

{#tests-body}

## Self-audit {#self-audit}

```
SA-1 real:     the test fires the generated PreToolUse dispatcher on a sandbox project with a
               real install-hooks --apply and a launch row from the generated PostToolUse(Agent)
               command; the snapshot runs the real script (rounds-r1)
SA-10 power:   N/A: kind change, no red run (L413-L415); the two plants are seen failing (#tests)
SA-8 handoff:  none: the brief skill's labelling rule is chg-texts' (the brief, L612)
```

{#self-audit-body}
