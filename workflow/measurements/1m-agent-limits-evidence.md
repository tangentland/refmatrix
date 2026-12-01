---
gmd: "0.1"
id: 1m-agent-limits-evidence
title: "1m evidence: what 49 agents did over 2026-11-29/30 (tool calls, commits, lane runs, active time against the box) and where each default limit would have stopped them"
tags: [measurement, agents, limits, hooks, lanes, process-v2]
metadata:
  node_type: measurement
  created: 2026-11-30
  author: ch-architect (Opus 5.5, spec-1m)
---

# 1m evidence: agent run limits {#root}

rel: evidence-for -> [[task-1m-agent-run-limits#root]]
rel: depends-on -> [[impl-task-agent-launch-ledger#shipped]]

Read-only, on copies in the session scratchpad (`…/scratchpad/1m/`): the subagent transcripts of
the two sessions with agents since 2026-11-29 (`32c160d3…` 27 agents, `9080ba4d…` 25; copied
16:06 PST 2026-11-30), the launch ledger `.refmatrix/agents/launches.jsonl` (6 rows: live
since 0.90.1 only) and the instruction ledger. 52 agent runs (49 names; `agent-defs` and
`build-h1c2` ran in both sessions), 160 rounds, 7,003 tool calls. {#source}

## Method {#method}

- **Round:** one message from the lead (the spawn prompt, or a later
  `<teammate-message teammate_id="team-lead">`) up to the next. The lead's boxes are read from
  the prompt's "time box: N min" text; 36 dispatch rounds state one. {#m-round}
- **Tool call:** an assistant `tool_use` item. **Commit:** a Bash call one of whose simple
  commands (split on newlines, `;`, `&&`, `||`, `|`; heredoc bodies dropped; leading `VAR=x`
  and `timeout`/`nohup`/`env` wrappers stripped) is `git [-C d] [-c k=v] commit`. **Lane run:**
  a simple command whose command word ends `lane-local.sh` or `lane-mini.sh` and has an
  argument. A first, regex-only count read 366 commit calls and 332 lane calls; the simple-command
  parse reads 347 and 249: a quarter of the "lane runs" were `grep`/`sed` of the lane scripts,
  and a Python heredoc carrying the text `git commit` counted as a commit. The hook must parse,
  not grep ([[task-1m-agent-run-limits#d3]]). {#m-counts}
- **Active minutes:** the sum of the gaps between an agent's consecutive tool calls, each gap
  capped at 10 min (the longest a foreground tool call can run). A stalled ask or a wait for the
  lead counts 10 min, not hours. {#m-active}
- **Cross-check against git:** own commits per branch (`git rev-list --first-parent --no-merges
  <merge-base>..HEAD` in the clone): build-1j 18, build-1j4 11, red-1k 4 (from its base
  `544f9c30`), spec-1k 4, build-267 (26.7) 35; the parsed transcript counts are 18, 11, 4, 4,
  35. build-h1c3 made 41 commit calls against 39 own commits on its two branches (34 on H1.c3,
  5 on `fix-0900-b2` under its Amendment 1; the other 2 calls not traced): a count per agent,
  not per branch. The brief's 92 and 70 count first-parent commits since 11-29 18:00, which
  include master's history below each branch. {#m-git}

## Per round {#per-round}

152 rounds with at least one call. {#per-round-lead}

| measure | p50 | p90 | p95 | max (who) |
|---|---|---|---|---|
| tool calls | 24 | 110 | 167 | 256 (build-295 r1, 278 min in a 300-min box) |
| commits (regex count) | 1 | 6 | 9 | 24 (build-295 r1) |
| lane runs (regex count) | 1 | 7 | 8 | 28 (build-267 r3; 15 by the parse) |
| edits of one file | 0 | 3 | 4 | 13 (fix-replay2 r1, productive) |
| identical consecutive calls | 1 | 1 | 1 | 7 (full-0900: polling a full-suite log) |
| span, min | 6 | 53 | 94 | 458 (fix-bsdpass-l369 r4: one 451-min wait) |

{#per-round-table}

**Against the box:** none of the 36 boxed dispatch rounds ran past its box (span/box p50 0.1,
p90 0.5, max 0.93, build-295). build-1j4 had run 130 of its 180 min at the copy (13:45 → 15:55,
still running), not past it. The overruns are in later rounds, which carry a box only in the
lead's message prose (20, 25, 40, 45 min), and in waits: 11 rounds hold a gap over 30 min
(build-h1c2 r4 277 min, the stalled ask; bsd-0900 r5 312; fix-bsdpass-l369 r4 451; red-1k r2
50, idle after its run ended). A PreToolUse hook acts only at a call, so it cannot see these
waits; `scripts/utilization.py`'s wall alert stays the lead's instrument for them. {#box}

## Per agent (one brief, all rounds) {#per-agent}

By class: **build** = `ch-builder`, `ch-implementer`, `ch-test-engineer`, `general-purpose` and
any type not listed (31 runs); **review** = `ch-bsd`, `ch-architect`, `ch-runner`, `Explore`
(21 runs). Commits and lane runs by the parse. {#per-agent-lead}

| class | measure | p50 | p90 | max (who) | max in a first round |
|---|---|---|---|---|---|
| build | tool calls | 139 | 295 | 590 (build-267, 10 rounds) | 256 |
| build | commits | 7 | 26 | 41 (build-h1c3, 10 rounds), 35 (build-267) | 22 (build-295) |
| build | lane runs | 5 | 16 | 31 (build-h1c3, build-267) | 11 (build-row4) |
| build | active min | 47 | 192 | 398 (build-267) | ≤ 278 (build-295, box 300; the round's span) |
| review | tool calls | 62 | 148 | 204 (bsd-0900, 6 rounds) | 130 |
| review | commits | 1 | 4 | 6 | 4 |
| review | lane runs | 0 | 2 | 5 | 3 |
| review | active min | 16 | 52 | 202 (full-0900, two full suites) | ≤ 97 (full-0900; the round's span) |

{#per-agent-table}

Rounds per agent: p50 2, p90 7, max 10 (build-267, build-h1c3). The two runs the user's ruling
was prompted by are the two 10-round builders: churn accumulates over lead-driven fold rounds,
not inside one round. {#churn}

## Replay: where each default set stops whom {#replay}

Each agent's calls replayed in order against a candidate set (counts per brief over all rounds;
active minutes against the dispatch box, else the class default); the first limit reached
stops the agent. "R1 stops" = agents stopped inside their first round, the no-go signal. {#replay-lead}

| set (build / review) | calls | commits | lanes | active | stopped | R1 stops |
|---|---|---|---|---|---|---|
| **chosen** | 400 / 300 | 30 / 10 | 20 / 6 | box, else 180 / 120 | 6 of 52 | **0** |
| tight | 300 / 200 | 20 / 8 | 20 / 6 | same | 8 | 1 (build-295, commit 21 in its 300-min box) |
| tighter | 250 / 150 | 15 / 6 | 15 / 4 | same | 13 | 2 |
| loose | 600 / 400 | 45 / 15 | 45 / 10 | same | 6 | 0, but no count limit ever fires: only time stops anyone |

{#replay-table}

Under the chosen set: build-267 stops at its 20th lane run (round 4), fix-0900 at its 400th
call (round 5), build-h1c3 at 60.5 active min against its 60-min box (round 3), build-h1c2 at
157.5 of 150 (round 4), fix-bsdpass-l369 at 60.0 of 60 (round 7), full-0900 at 184.6 of 180
(round 2, its second full suite). Each would have needed one amendment; 46 runs none. {#replay-chosen}

## Bands {#bands}

Go / no-go for each default, before the install (on the replay above) and after it (on the
first 7 days of stop rows). {#bands-lead}

| limit | go band (pre-install) | no-go | after 7 days: keep / raise / lower |
|---|---|---|---|
| tool calls | build 300-500, review 160-350: no first-round stop, still fires on a 7-round run | below the first-round max (256 / 130) | stops ≤ 15% of agents launched → keep; 15-30% → raise to 1.25 × the week's p90; any first-round stop the lead amends without a change of plan → raise to 1.25 × that agent's final count |
| commits | build 25-34, review 6-12 | below 23 (build-295's first round) | same rule; a hand-stopped runaway (TaskStop or a stop message) with no limit fired → lower the nearest limit to its count at the stop |
| lane runs | build 16-30, review 4-8 | below 12 (first-round max 11) | same rule |
| active min | the box, factor 1.0; default 180 / 120 when a brief states none | a factor below 1.0 (0 of 36 boxed first rounds reached 1.0) | a first-round stop by time in more than 1 in 10 boxed agents → the boxes are short, said to the lead; not a code change |
| cost | mean added wall time per replayed subagent call ≤ 60 ms | > 120 ms: not installed, the numbers go to the user | 60-120 ms: installed; a queue row moves the count into the shell prefilter |

{#bands-table}

Candidates dropped: **edits of one file** (13 in productive rounds; no loop in the data) and
**identical consecutive calls** (the maximum, 7, is a runner polling a log). {#dropped}

## Cost {#cost}

The PreToolUse dispatcher already starts Python for 83% of subagent calls (5,816 of 7,003
replayed against the live prefilter sidecar: Bash 84%, Edit 97%, Read 58%). A Python start of
`rmx rules fire` measured 227 ms median (p90 242, 15 runs, load 5.6-9.8, a throwaway root). The
`rmx focus hook --event tool-pre` entry already starts Python on every call, and Claude Code
runs a call's hooks in parallel, so the 17% newly sent to Python cost CPU more than wall time;
the band in [[#bands]] decides. {#cost-body}

## The utilization watch cannot be the time-box observer (bug-452) {#watch}

rel: evidence-for -> [[task-1m-agent-run-limits#d13]]

`scripts/utilization.py watch` exits 3 at its first alert of any kind (`main`: `if
s["alerts"]: return 3`), so one advisory ends it. On 2026-11-30 it exited three times in 20
minutes (bug-452, the lead's report):

| exit | alert | needs the lead? |
|---|---|---|
| 1 | stale `lane-groups.conf` registrations: finished agents at "807/60 min" | no: the agents had ended |
| 2 | load 49.3 during a reingest | no: expected load |
| 3 | "POP behind build-1j4": an agent's own commit not yet named in the POP | no: a busy agent commits faster than the POP is updated |

{#watch-table}

So the watch is not the standing check for time boxes. Two things follow, and the spec's D13
takes both. First, the box is enforced at the agent's own calls by the hook (active minutes,
[[task-1m-agent-run-limits#d2]]); the 150% wall alert over `lane-groups.conf` registrations
becomes advisory, since a registration goes stale the moment its agent finishes. Second, the
one time signal a hook cannot see, an agent stuck on a single call (the 277-min stalled ask,
build-h1c2 r4, [[#box]]), is read from the launch ledger (`agent_ledger.open_agents`, activity
`waiting`) and stays a stop alert. Every other advisory class (load, Spotlight, hogs, the
per-repo lane cap, POP drift) is logged and printed once, and the watch keeps going. {#watch-body}
