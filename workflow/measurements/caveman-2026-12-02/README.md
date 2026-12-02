---
gmd: "0.1"
id: caveman-2026-12-02
title: "Caveman on/off: what it can save here, measured from 21 lead sessions, and the A/B that would settle it"
tags: [measurement, caveman, tokens, cost]
metadata:
  node_type: measurement
  created: 2026-12-02
---

# Caveman on/off {#root}

The user asked (2026-12-02): "can we do a caveman on/off test to see if helps or not". Before any
test, the 21 main-session transcripts of this project with 20+ API messages (2026-10-20 to
12-02, all of them with caveman on; none is a baseline) bound what caveman can change. {#ask}

## The token mix {#mix}

`token_mix.py` (usage deduped by message id; cost weights at list ratios: input 1, cache write
1.25, cache read 0.1, output 5), medians per session:

| measure | value |
|---|---|
| output tokens per API message | 726 |
| output share of all tokens | 0.2% |
| output share of cost | 8.3% |
| cache-read share of cost | 82.5% |
| visible reply text share of output tokens (chars / 4) | 8.5% (pooled 9.1%) |
| visible reply text share of cost (pooled) | 0.73% |

Caveman shortens only the visible reply text. Thinking and tool calls are most of the output
tokens, and the context re-read on every call is most of the cost. {#mix-read}

`context_share.py`: the lead's own reply text is a median 1.6% (p90 3.1%) of the context each
call re-reads (reset at each compaction). {#context}

## The ceiling {#ceiling}

If caveman off makes reply text k times longer, the cost rises by about
`0.73% x (k - 1)` (the text itself) plus `82.5% x 1.6% x (k - 1)` (the re-read context), about
`2% x (k - 1)`: **about 2% at k = 2, about 4% at k = 3.** Session-to-session noise in cost per turn
is far larger, so a test that compares total cost cannot see it. A valid test measures k, which
is large and easy to see, and applies the shares above. {#ceiling-read}

## The test {#test}

- **Arm off:** a window of 3+ lead sessions (20+ API messages each) with caveman off machine-wide.
  The flag `~/.claude/.caveman-active` is shared by every session and read on every prompt, so
  the switch is by time window, not per session: `~/.config/caveman/config.json`
  `{"defaultMode": "off"}`, or `CAVEMAN_DEFAULT_MODE=off` for every launch in the window.
- **Arm on:** the 21 sessions above (and any after the window).
- **Measure:** `token_mix.py` split by window: reply text tokens per text block and per user
  turn gives k; the cost effect follows from `#ceiling`. The user's own read of the two arms
  (clear, fast to read, any misread) is the second measure; tokens cannot show it.
{#test-design}

## Bands, set before the off arm runs {#bands}

| caveman saves | action |
|---|---|
| under 2% of cost | cost is no reason: keep whichever reads better to the user |
| 2% to 5% | small: still the user's reading preference |
| 5% or more | keep caveman for cost unless it reads worse |

{#bands-table}

Expected from `#ceiling`: 2% to 4%. {#expected}
