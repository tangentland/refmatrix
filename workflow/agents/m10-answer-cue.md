---
gmd: "0.1"
id: agent-brief-m10-answer-cue
title: "Brief: M10, does an answer prompt retrieve better when its question is added to the cue? (Q96 = a, L265)"
tags: [agent-brief, measurement, m-lane, scan-prompt, cue]
metadata:
  node_type: brief
  created: 2026-11-25
---

# M10: the question behind an answer {#root}

rel: implements -> [[plan-of-plans#questions]]
rel: derives-from -> [[exploration-meta-associations]]
rel: related-to -> [[task-10.4-non-human-prompt-gate]]

**Why.** About a third of the user's prompts answer the lead's questions ("q94 - yes a", "push";
12 of 37 human prompts in session 767af9df). scan-prompt sees only the answer's tokens, so `q94`
matches the POP `#questions` table by name and nothing about the question's subject. The user
asked whether the question should join the cue (Q96 = a: measure first). {#why}

## Arms and metric {#arms}

On M4's time-ordered split and joins (`m4_common.py`), for every human prompt, the scan-prompt
retrieval is recomputed offline on a read-only catalog copy under three cues:

1. **prompt** (today's cue);
2. **prompt + Q row:** the `Q<n>` ids in the prompt resolved to their POP `#questions` rows (the
   POP as of the prompt's time: `git show <sha>:workflow/plan-of-plans.md` at the last commit
   before it), the row's question and options text added;
3. **prompt + last reply:** the terms of the session's last `say` event before the prompt (the
   ring holds the lead's reply as recorded by the Stop hook).

Metric: reach@k (k = scan-prompt's own budget) of the turn's first newly touched files, as in
M4; also the share of calls that return nothing, and payload bytes. Split by prompt family:
answer (a `Q<n>` id or a bare yes/no/go/push/agree), ack, other. Bands with an action each,
committed before any result. A touch is proximity, not use (r12). {#arms-body}

## Rules {#rules}

As M4 ([[agent-brief-meta-assoc-measure#rules]]): copies only, read-only, nothing raw in the
repo (no prompt, reply or question text; ids, counts, rates), M4's split, a name for a mechanism
only after measuring it. The recomputed retrieval must use the product's own scan code
(`scan.scan_prompt` on the copy), not a re-implementation. Work in
`/Volumes/littlebig/refmatrix-m4` on a branch `m10-answer-cue` from the dev tree's `master`; add
`#m10` to `docs/architecture/explorations/meta-associations.md`. Report the pre-registration
sha, the final sha, and one line per arm and family (metric, interval, band, action).
