---
gmd: "0.1"
id: 1k-compaction-evidence
title: "1k evidence: the lead's context size and auto-compact point, warning time, memory-bridge cost, recall-side sizes and latencies (2026-11-30)"
tags: [measurement, compaction, save-state, recall-state, memory-bridge, hooks]
metadata:
  node_type: measurement
  created: 2026-11-30
---

# 1k compaction evidence (2026-11-30) {#root}

rel: evidence-for -> [[task-1k-compaction-save-state#decisions]]
rel: related-to -> [[c1-ac3-live-compaction-2026-11-24#records]]
rel: related-to -> [[instruction-probes-2026-11-25#verdicts]]

Read by spec-1k. Everything here was read from copies or by reading logs; no live store was
written:
- five lead transcripts;
- the tails of `.refmatrix/rmxd.log` and `cli.log`;
- `.refmatrix/handoffs/`;
- the settings files.

Shapes and numbers only, no prompt text. {#scope}

## Context size {#usage}

The context size is the sum of three `usage` fields: `input_tokens`,
`cache_creation_input_tokens` and `cache_read_input_tokens`. They come from the newest main-chain
`assistant` row whose `message.model` is not `<synthetic>`. That sum trails the next boundary's
`compactMetadata.preTokens` by 0.1-1%. This holds across 21 auto boundaries in 5 transcripts,
Claude Code 2.1.323 and 2.1.332.

Subagent and teammate rows are not in the lead's file; they are in `<session>/subagents/`. The
lead's file is 40 MB, so read only its tail.

## The auto-compact point {#point}

- `.claude/settings.local.json` sets `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE=70`. The Bash tool's process
  sees `pct=70`, and hooks are spawned by the same parent.
- 16 of the 21 boundaries have `preTokens` between 685,488 and 691,285. The last usage before them
  was between 681,763 and 685,695.
- The formula `pct/100 x (W - 20,000)` gives 686,000 at W = 1M, which is inside that band.
- The window W is not in the transcript: `model` is `claude-opus-5-5`, with no `[1m]` suffix. Two
  `preTokens` values, 739,449 and C1's 804,345, prove W = 1M for that model.
- The other 5 boundaries fall between 280,101 and 629,179. They fit a lower override at the time.
- No other project's recent transcripts hold a compaction, so the default point (no override) is
  unobserved.

## Warning time {#warning}

At 85% of 686,000 the trigger point is 583,100. 17 of 20 crossings came this far ahead of
compaction:
- 10-103 min, median ~33 min;
- 15-71 lead tool calls.

3 compactions came below that point.

## Memory-bridge cost {#bridge}

- Daemon `ingest-progress` lines over 420-460 memory files, mostly unchanged: a job takes 14-44 s,
  once 93 s.
- A manual `save-state` with the bridge took 29.0 s.
- PreCompact without the bridge took 0.97 s and 6.5 s.
- The SessionStart catch-up bridge matches `startup|resume|clear`, never `compact`.

## Recall side {#recall}

- Handoff files since bug-318 are 6,755-14,207 B. `HANDOFF_MAX_BYTES` is 40,000.
- `handoff.md`'s `#active-goal` block is 5,005 B.
- Estimated new file size, at most ~35 KB:
  - today's 14.2 KB;
  - memories pack, at most 9,000 B;
  - focus, at most 1,500 B;
  - the goal block, at most 8,000 B;
  - agents, at most 7,000 B;
  - versions and bridge, ~0.5 KB.
- `cli.log` latency p50 / p90 / max:

  | Command | p50 | p90 | max |
  |---|---|---|---|
  | `recall-state --handoff` | 240 ms | 578 ms | 3,132 ms |
  | `memory recall --session-start` | 84 ms | 304 ms | 424 ms |
  | `focus context` | 25 ms | 35 ms | 35 ms |

- No real `source=resume` envelope is on record. P3, P5 and P8 keep hashed key shapes only.
