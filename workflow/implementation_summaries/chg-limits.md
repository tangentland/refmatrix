---
gmd: "0.1"
id: impl-chg-limits
title: "chg-limits: agents ask the lead for a raise, near and at a run limit (L558)"
tags: [implementation-summary, agent-limits, change]
metadata:
  node_type: implementation-summary
  status: complete
  kind: change
  created: 2026-12-07
---

# chg-limits {#root}

rel: implements -> [[agent-brief-chg-limits]]
rel: amends -> [[task-1m-agent-run-limits#d5]]

`kind: change` (L413-L415: one agent, no red run). Branch `chg-limits`, base `3e89b133`; the
tested sha is `38b9c30d` (this summary is committed after it). Ruling: L558 (the user): agents ask the lead to raise their allocation,
so the lead can judge whether they are being effective. {#lead}

## What shipped {#shipped}

| where | what |
|---|---|
| `src/refmatrix/agent_limits.py` | `near_at` (80% of a limit; one short of it for a limit under 5, where 80% falls on the limit; never below 1), `near_keys` (limits at `near_at` with no `{notice, max}` row at the current value), `near_notice` (the one line: the four counts against their limits and the raise request), `RAISE_REQUEST`; `Step.begin` sets `notice` on an allowed call; `Step.notice_given` writes one `{t, notice, n, max}` row per limit; `_is_count` skips notice rows (so `tally`, `utilization.py`, `flow-report.py` and `stats-limits-review.py` read them as no call); `_reason` (at a limit) and `_own_brief_reason` (D7) ask for the same request; the module docstring says why (L558) |
| `src/refmatrix/instructions.py` | `fire`: the notice goes first in the call's context when the units' outcome is a context or nothing, its row written only then (under a deny, an ask or a gate it stays armed); a context unit is packed under the cap less the notice's bytes (`_notice_bytes`), and `_with_limits_notice` merges; a notice over the cap is not shown and is one counted failure |
| `tests/test_agent_limits.py` | `test_the_near_limit_notice_is_given_once_per_limit_and_a_raise_rearms_it`, `test_the_near_limit_notice_rides_with_a_context_and_waits_out_a_gate[context-unit, gate-unit]`; `assert_limit_deny` and the own-brief test check the four request items; the calls that now carry a notice (`_reach`, the gap, no-launch-row and other-keys cases) assert "not blocked" instead of "nothing" |

## Orient {#orient}

- Memory recall (`every_dispatch_states_its_limits`, `limits_line_no_zero`): the mod's recall
  timed out (daemon busy, `VerbBusyError` after 25 s); the rules are in the MEMORY.md index
  lines (L416 bug-467; a limits line never holds `=0`), not otherwise read.
- Context lookup on `agent_limits.Step`: read the module whole; `instructions.fire` is its one
  caller (`instructions.py` `fire`).
- Registry, "limit": bug-465 (foreground agents never limited), bug-480 / bug-548 (`=0`),
  bug-494 (an amendment lost uncommitted), the lane-limit row (the Nth lane run cannot be
  watched). None shares this change's mechanism (no warning before a deny); bug-548's
  fail-open-and-count rule is followed. {#orient-body}

## Census of sites {#census}

Every text by which the limits step tells an agent about its limits: the deny at a limit
(`_reason`), the deny of an edit to its own brief (`_own_brief_reason`, an agent that wants
more), and the new notice. All three carry `RAISE_REQUEST`. The lead's dispatch hold
(`_hold_reason`) speaks to the lead, not to an agent, and is unchanged. Readers of the limits
file: `tally`, `stopped_state` (skips notice rows: they are neither stop, denied nor count),
`scripts/utilization.py`, `scripts/flow-report.py`, `scripts/stats-limits-review.py` (all read
counts through `tally`).

## Self-audit {#self-audit}

- **SA-1 real:** every case fires the GENERATED PreToolUse dispatcher command (`/bin/bash -c`,
  the envelope on stdin) in a sandbox project after a real `install-hooks --apply`, launch rows
  from the generated PostToolUse(`Agent`) command: the path a subagent's call takes. The notice
  as printed: `[rmx limit] near-agent: near a run limit (commits): tool_calls
  5/400, commits 4/5, lane_runs 0/10, active_min 0/180 (<brief>). If you expect to need more,
  send the lead a raise request now: the shas done, what is left, the amount you need and why;
  the lead decides (L558).` (the shape `assert_near_notice` pins).
- **SA-10 power:** N/A, `kind: change` (L413-L415: no red run; the brief names the tests).
- **SA-8 handoff:** see [[#open]]; nothing deferred as a defect.

## Runs {#runs}

- Mini lane `rmxtest1`, sha `ba448eea` (notice, at-limit deny), log
  `workflow/review-output/chg-limits-a.log`: `tests/test_agent_limits.py` `69 passed in 124.30s`.
- Mini lane, sha `38b9c30d` (adds the own-brief deny's request), log
  `workflow/review-output/chg-limits-b.log`: `tests/test_agent_limits.py` `69 passed in 131.39s`.
  Two of the brief's three lane runs.

## Open {#open}

- The spec's D5 still quotes the old fixed reason text
  ([[task-1m-agent-run-limits#d5]]); the code's text now adds the raise request. The spec is not
  this change's to edit (brief: no other change); the lead or an architect amends it.
- The brief skill's item 8 (`.claude/skills/brief/SKILL.md` and its packaged copy) says what
  happens at a limit but not the 80% notice or the raise request; a one-line change for the lead.
- The threshold for a limit under 5 is one short of the limit, not 80% (80% of 3 lane runs
  falls on the limit, so the notice would never come): a reading of the brief, stated here.
