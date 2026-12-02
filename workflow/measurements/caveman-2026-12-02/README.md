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

## Which rule earns {#which-rule}

The plugin's own eval (`evals/snapshots/results.json`, 10 generic dev questions, Opus 4.6,
2026-04-08; one run per prompt and arm) has a control arm, `Answer concisely.`: total words
1211 baseline, 1258 terse, 608 caveman, so caveman is 52% shorter than terse. In the terse arm's
words, articles are 4.5%, filler words 0.1% and hedges 0.3%. Dropping them accounts for about a
tenth of the cut. The rest is content: on "Explain database connection pooling" terse gives a
bold-headed explainer with numbered steps and a parameter list, and caveman gives one five-line
paragraph. The rule that earns is "say only what the reader needs, in a few lines", not the
grammar rules. In this workload (one hand-written status report, `#example`) the same holds:
the off version adds connective clauses and framing sentences more than articles. {#which-rule-read}

**The example (2026-12-02):** one deploy report written both ways: on 362 chars / 54 words, off
756 chars / 132 words, k = 2.09. One sample, written knowing the test. {#example}

## The replacement {#replacement}

One rule in place of the plugin, keeping full sentences:

> Replies lead with the answer or the result. Say only what the reader needs to act on: no
> restating the question, no recap of what you did unless asked, no headings or lists for a
> reply under five lines, no pleasantries or hedges. Plain sentences, short words. Code,
> commits and docs are written normally.

Its home is the user's own `~/.claude/CLAUDE.md`, loaded once and cached, for every project; a
reply style is the user's preference, not something rmx ships to consumers. If it drifts in long
sessions (caveman drifted in session 57db795b too), a one-line per-prompt reminder moves into the
user-level config rmx's UserPromptSubmit entry already runs. The A/B gains a third arm: caveman,
the rule, neither. {#replacement-home}

## What else the plugin brings, and its use {#feature-use}

`feature_use.py` over every project's transcripts under `~/.claude/projects` (the 90-day local
window; tool_use ids deduped; it finds this session's `release-deploy` Skill call, so it can
find a use): caveman skill calls 0 (`caveman-commit`, `compress`, `caveman-stats`,
`caveman-review`, `cavecrew`), `cavecrew-*` agent spawns 0, `/caveman*` commands 0, `/commit` 0
(the one hit is CLAUDE.md's own text in session 57db795b). The status line
(`~/.claude/statusline.sh`) has no caveman part. Compress ran once, 2026-06-10, on viascope's
`CLAUDE.md` (its `CLAUDE.original.md`); that file has since grown past the original (26 KB vs
20 KB). Disabling the plugin loses nothing in use. {#feature-use-read}

## The window {#window}

Q186 = a (L435, 2026-12-02): the rule arm starts at the uninstall (L434, about 10:35Z); every
lead session after it runs under `~/.claude/CLAUDE.md` `#reply-style`, with no caveman. Once 3
lead sessions with 20+ API messages have run, `python3 token_mix.py` prints k (reply characters
per text block and per API message, rule over caveman) and the cost change, about 2% x (k - 1),
which `#bands` reads with caveman's saving as that change. The user's own read of the two arms is
the other measure. **Dropped by the user the same day (L436): not run.** {#window-body}

