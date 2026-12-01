---
gmd: "0.1"
id: agent-brief-spec-1m
title: "Brief: spec-1m (ch-architect, Opus 5.5), POP row 1m: agent run limits enforced by a hook (L403)"
tags: [agent-brief, spec, agents, limits, hooks]
metadata:
  node_type: brief
  created: 2026-11-30
---

# spec-1m: agent run limits {#root}

rel: implements -> [[plan-of-plans#queue]]

You are spec-1m, `ch-architect` on Opus 5.5. Write ONE one-page feature spec (process v2: feature
level, the smallest mechanism that closes the gap) with its RED test list, for POP row 1m. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-spec-1m`, branch `spec-1m`, base master `5e5f9eac`.
  Write `workflow/plans/task-1m-agent-run-limits.md` (GMD, `metadata.status: drafting`), evidence
  in `workflow/measurements/1m-agent-limits-evidence.md`; commit both. No code. Report as text.
- **The ruling (L403, the user):** "we need guards in place to stop agents from looping
  uncontrolled - limits on number of commits, time, etc". Enforced by a hook, not the brief's
  prose; at a limit the agent stops and reports to the lead; a limit is raised only by a recorded
  amendment.
- **What exists:** briefs state a time box in prose; `scripts/utilization.py watch` alerts at 150%
  of a box registered in `scripts/lane-groups.conf` (alert only, exits at its first alert, and
  stale registrations fired it on finished agents today); the launch ledger
  `.refmatrix/agents/launches.jsonl` (row 1c, live since 0.90.1: `agent_id`, `name`, `brief`,
  `clone`, launch time); the PreToolUse dispatcher `rmx rules fire` sees a subagent's `agent_id`;
  a PreToolUse **ask** from a background subagent stalls it until the user answers
  (`reference_subagent_hook_ask_stalls_2026_11_29`), so a limit is a **deny** with a reason.
- **Evidence to measure (read-only, on copies):** today's agents: own commits per branch
  (`git rev-list --first-parent --no-merges <base>..<branch>`: build-1j 18 in ~45 min, build-1j4
  11, red-1k 4, spec-1k 4; 26.7 92 and H1.c3 70 over their multi-round runs since 11-29 18:00),
  wall time against box (build-1j4 past its 180 min; red-1k idle 50 min after its run ended), lane
  runs, tool calls per agent (the subagent transcripts under
  `~/.claude/projects/-Users-tholley-claude-tools-refmatrix/<session>/subagents/`). Set each
  default from that distribution with go / no-go bands.
- **Settle:** which limits (commits, wall time, lane runs, tool calls, repeated edits of one file
  are candidates; keep the ones the evidence supports); where a limit comes from (a default per
  agent type, the brief's frontmatter, an amendment); what the agent may still do at a limit (its
  report, `SendMessage`); how the lead sees it (one line, counted); the lead session itself is not
  limited. Name what other in-flight tasks touch (green-1k: `hooks.py`, `handoff.py`; I1.g: the
  Agent gate).
- **Read first:** `workflow/plans/process-v2.md`; the agent-start-context spec
  (`workflow/plans/task-agent-start-context.md`) and the launch-ledger summary (row 1c); the spec
  lessons `workflow/spec-lessons.md`; `workflow/templates/task-spec.md`.
- **Hard rules:** read-only against every live store (lookups via
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` or the read-only MCP tools); no
  filesystem search from `/`; measurements on copies under the scratchpad.
- **Orient first:** a memory recall on "agent time box overrun loop"; context lookups on
  `agent_ledger`, `rules fire`, `utilization.py`; a bug-registry search for the `budget-latency`
  and `other` families; name what you found.
- **Time box:** 60 minutes; report when done or blocked, with the decisions and any question for
  the user (with your recommendation).

## Dispatch {#dispatch}

Dispatched 2026-11-30 ~16:15 PST by the lead (`ch-architect`, `model: opus`).

## Amendments {#amendments}

None yet.
