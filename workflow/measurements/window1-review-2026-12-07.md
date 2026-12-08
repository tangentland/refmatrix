---
gmd: "0.1"
id: window1-review-2026-12-07
title: "Window 1's asks judged, and the agent limits' 7-day review (L590)"
tags: [measurement, window-1, instructions, agent-limits]
metadata:
  node_type: measurement
  created: 2026-12-07
---

# Window 1's asks judged, and the agent limits' 7-day review {#root}

rel: implements -> [[plan-of-plans#queue]]
rel: derives-from -> [[1m-agent-limits-evidence#bands]]

The lead, 2026-12-07, on L590 ("Review now, bring results"). Inputs: the ask list
`workflow/review-output/stats/window1/asks-2026-12-07.txt` (21 asked rows since 2026-11-29),
each joined to its command through `scripts/stats-window1-asks.py`'s transcript join (the
ledger stores no command: bug-390), and the subagent transcripts of the last 7 days. {#lead}

## Window 1: each ask judged {#asks}

A fire is **right** when the command broke the rule the unit guards, whatever the user then
allowed; an **over-block** when it did not. {#asks-rule}

| unit | right | over-block | the over-blocks' shape |
|---|---|---|---|
| `find-from-root` | 1 (`find /` from red-244) | 0 | - |
| `no-skipped-groups` | 1 (bsd-0900's planted `-k` probe) | 0 | - |
| `test-output-to-file` | 1 (the same probe) | 4 | pytest in another repo (`llm-tldr-alias-fix`): the rule is this repo's |
| `deploy-from-master` | 1 (an ff-merge from `rel-0904`) | 4 | reads and `status` of `~/refmatrix`, a backup loop, a pull of a tag that is on `master` |
| `add-all-shared-tree` | 1 (`git commit -am` in the dev tree) | 3 | throwaway repos in a scratchpad, an agent's own littlebig clone |
| `dev-rmx-live-store` | 0 | 5 | a throwaway `HOME`/`RMX_HOME` set in the command, a clone's cwd, a read-only `install-hooks --check` |
| `subagent-store-write` | - | - | 1 row with no transcript (unjoined) |

{#asks-table}

5 right, 16 over-blocks. 8 of window 1's 15 units never fired in the 9 days: no evidence either
way. {#asks-sum}

**Reading:** `find-from-root` and `no-skipped-groups` fired only rightly and can go to `deny`.
The four over-blocking units each misread the command's scope (another repo, a throwaway
environment, an agent's own clone, a read): a `deny` would have stopped 16 allowed actions, so
they stay `ask` until their matchers see scope; each is a bug row. The 8 silent units stay
`ask`. bug-396 (a background subagent cannot answer an ask) stands beside any promotion.
{#asks-reading}

## Agent limits: 7-day review {#limits}

170 agents launched in the 7 days (the launch ledger). Stops, counted from tool results that
deny at the limit (`LIMIT <key> n/n`): {#limits-lead}

| limit | agents stopped | share | band ([[1m-agent-limits-evidence#bands]]) |
|---|---|---|---|
| `lane_runs` | 11 | 6.5% | ≤ 15%: keep; the stops sit at briefed limits 1-4, 6 and 12, bug-488's shape |
| `commits` | 3 | 1.8% | keep |
| `tool_calls` | 1 | 0.6% | keep (one brief set 3) |
| `active_min` | 0 | 0% | keep |

{#limits-table}

**Reading:** every default stays. The `lane_runs` stops are bug-488's (the Nth run cannot be
watched), which 0.94.0 fixes under row lc (L590). {#limits-reading}
