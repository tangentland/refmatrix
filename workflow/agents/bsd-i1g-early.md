---
gmd: "0.1"
id: agent-brief-bsd-i1g-early
title: "Brief: bsd-i1g-early, the early ch-bsd look at I1.g's spec and RED tests before GREEN (L369), task scope only"
tags: [agent-brief, ch-bsd, i1g, early-look, subagent-start]
metadata:
  node_type: brief
  created: 2026-11-30
---

# bsd-i1g-early: look before GREEN {#root}

rel: depends-on -> [[agent-brief-red-i1g]]

The user ruled L369 (Q128): a critical-path task gets an early ch-bsd look at its spec and its
test-first commit, **before the change, scoped to the task only**; its findings become acceptance
criteria for the builder. I1.g is critical path (the SubagentStart dispatcher entry is hook
runtime, L357). Its RED is done (`d1d33de8`, red-i1g, from base `1ff42a00`), and its GREEN waits
for H1.c3 to merge. This look runs now so its findings are folded into the tests before GREEN
starts (the user: "run the I1.g early look now"). {#lead}

## Where {#where}

- Clone `/Volumes/littlebig/refmatrix-bsd-i1g-early`, branch `bsd-i1g-early` at `d1d33de8` (the
  RED head; lane group A). Read-only review: commit nothing but probe scripts, and only here.
- Master has moved since the RED's base `1ff42a00`: window 1 installed in ask mode (`18d3ae80`),
  H1.c2 (`396c0afd`), the subagent launch ledger (`375d09bb`: a generated PostToolUse(Agent) and
  SubagentStop pair, beside I1.g's SubagentStart entry), the agent definitions (`154edf70`).
  Master is at `a91039ba` or later: `git fetch origin` reads it.

{#where-body}

## What to look at {#scope}

- The spec `workflow/plans/task-agent-start-context.md` (D1 onward, R0, its acceptance criteria)
  and its rulings L343, L344 (`workflow/ledgers/rulings.md`).
- The RED: `git diff 1ff42a00..d1d33de8` (7 commits) and its notes
  `workflow/review-output/i1g-red-notes.md` (E lines, mutation contract M1-M20, traps 1-10).
- The questions: does each test fail for the reason it names, and can it pass only through the
  entry point the spec names (generated SubagentStart command, `/bin/bash -c`, real envelope)?
  Does any AC leave a gap a GREEN could pass without the behaviour (a guard that cannot fail, a
  patched value, a fixture that stands in for the producer)? **Does any test or spec line
  contradict what master now holds** (window 1's ask units, the launch ledger's SubagentStop
  entry and its `rmx handoff agent` command, the generated-config order, H1.c2's VERSIONS and
  stamps, bug-399's AC-13 xfail)? Will the RED merge onto master cleanly, and which tests go
  stale on the merge?
- **Task scope only** (L369): no range review, no carried-over OPEN rows, no other task's code.

{#scope-body}

## Rules and report {#rules}

- Rate under the clone's `.claude/skills/bsd-pass/SKILL.md` and `.claude/agents/ch-bsd.md`.
- **Orient first:** a memory recall on SubagentStart / agent-start context / the dispatcher, a
  context lookup on `instructions.py`'s dispatcher and `hooks.py`'s entry rendering, and a
  bug-registry search by mechanism (the hook-runtime and `generated-config` families). Name what
  you found.
- Read-only against every live store; lookups via
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` read verbs or the read-only MCP
  tools; never export `REFMATRIX_ROOT`; never run `rmx sync/ingest/memory add|forget/daemon/hub`;
  never search the filesystem from `/`; avoid `cd "$VAR"`. A probe runs dev code on a throwaway
  store under a short `mkdtemp()` root.
- Tests only through `scripts/lane-mini.sh` (group A) on a committed sha, at most 2 runs, never
  slot 7. Watch your logs yourself.
- Your final message is your report, as text: each finding with its level, evidence and **the
  acceptance criterion it becomes** (one line each, ready for the GREEN brief), the tests that
  go stale on a merge onto master, and a verdict: GREEN may start as specced, or start after the
  listed ACs are added. Do not write the report file; the lead persists it. Box: 90 minutes;
  report when done or blocked.

{#rules-body}

## Dispatch record {#dispatch}

| launched | parent session | agent id | type | agent transcript |
|---|---|---|---|---|
| 2026-11-30T02:32 PST | `32c160d3-bbbe-4d52-a5bb-d3af4478aac1` | `absd-i1g-early-faf6c28257df912e` | ch-bsd (in-process teammate) | `/Users/tholley/.claude/projects/-Users-tholley-claude-tools-refmatrix/32c160d3-bbbe-4d52-a5bb-d3af4478aac1/subagents/agent-absd-i1g-early-faf6c28257df912e.jsonl` |

{#dispatch-body}
