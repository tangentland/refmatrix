---
gmd: "0.1"
id: agent-brief-hist-specs
title: "Brief: hist-specs (ch-architect): compare each unbuilt spec with its longer version in history and list what the current text lost (L554)"
tags: [agent-brief, review, specs]
metadata:
  node_type: brief
  created: 2026-12-07
---

# hist-specs: what the shorter specs lost {#root}

rel: implements -> [[plan-of-plans#queue]]

You are hist-specs, `ch-architect`. **Kind of work:** a read-only review. You write no spec, no `src/`, no test. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-hist-specs`, branch `hist-specs`, base master (the dispatch names the sha). No test runs.
- **Why:** specs written under the one-page rule (L165 to L550) dropped detail to fit. The user asked that every unbuilt spec be compared with any more detailed version in its history (L554). `scripts/spec-history.py` found four:
  1. 26.5: `workflow/finished/plans/task-26.5-memory-organise-verb-2026-11-27.md` (1,789 lines) against the current spec (493, redone under L552).
  2. 29b: `workflow/plans/plan-29-code-quality-tasks/task-29.5-split-giant-modules.md` at `a0ca8577` (1,579, 2026-11-26) against the current one (582). Skip the old text's built part (the `cli` package, shipped in 0.90.4).
  3. 10.4: `workflow/plans/plan-10-injection-dedup-tasks/task-10.4-non-human-prompt-gate.md` at `ff8ca4dc` (329, 2026-11-13) against the current one (269).
  4. 1s: `workflow/plans/task-1s-gmd-section-verb.md` (283, approved L468) as the source of 35.4 and 35.0's D3-D4 (`workflow/plans/plan-35-lean-bookkeeping-tasks/`).
- **The task:** per pair, every detail in the older text that the current one lacks: a decision or its reason, an AC or its test, an interface or format, a failure mode or refusal, a bound, a caller, a migration step, a risk. Classify each: **dropped** (a later ruling, answered question or scope cut removed it: cite the L or Q id), **superseded** (code or a built task now settles it: cite file:line or the task), or **lost** (still needed and missing). Only `lost` items go to the authors; list the other two briefly so the lead can check the calls. Read the rulings at `workflow/ledgers/rulings.md` and questions at `workflow/ledgers/questions.md` before you call anything dropped.
- **Coordination:** rev-specs reviews 35.0, 35.4 and 29b against plan, code and rulings at the same time. Your job is the history diff only; where an item would duplicate one rev-specs already committed on its branch, say so.
- **Artifact:** `workflow/review-output/spec-history-gaps-2026-12-07.md` (GMD), one section per pair, each `lost` item one line with the old text's anchor and the current spec's anchor it belongs under; commit it on your branch; a summary by SendMessage.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never export `REFMATRIX_ROOT`; lookups through `scripts/rmx-master` or the read-only `mcp__rmx__*` tools; old versions through `git show <sha>:<path>`.
- **Orient first:** a memory recall on spec reviews and the one-page rule; read L550-L554; name what you found.
- **Time box:** 150 active minutes; report when done or blocked.

limits: tool_calls=400 commits=6 lane_runs=1 active_min=150

## Amendments {#amendments}
