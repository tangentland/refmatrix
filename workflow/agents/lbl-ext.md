---
gmd: "0.1"
id: agent-brief-lbl-ext
title: "Brief: lbl-ext (ch-architect, a labelling measurement): about 45 more replay rows for plan-36's injection gate, blind to the arms"
tags: [agent-brief, measurement, labelling, plan-36]
metadata:
  node_type: brief
  created: 2026-12-08
---

# lbl-ext: extend the replay's rows to about 90 {#root}

You are lbl-ext, `ch-architect`. **Kind of work:** a labelling measurement; no `src/` change,
no tests. Ruling L615 (`workflow/ledgers/rulings.md`): the injection gate's 46 rows have too
little power, so extend them to about 90. You build the new rows only; rep-scope runs the arms.
**Stay blind to every arm's result:** do not read the results, verdict or reach sections of
`plan36-scope-baseline-2026-12-08.md` or `plan36-lexical-graph-2026-12-08.md`, and rank
nothing. Your rows are the held-out confirmation set. {#lead}

rel: derives-from -> [[plan36-replay-2026-12-07]]

- **Where:** this clone, branch `lbl-ext` from master `0487b639`. Output in
  `workflow/measurements/plan36-rows-ext-2026-12-08/`: `rows-ext.tsv` and
  `prior_gists-ext.tsv` in exactly the format of the original `rows.tsv` and `prior_gists.tsv`
  (`workflow/measurements/plan36-replay-2026-12-07/`), and a short GMD doc
  `workflow/measurements/plan36-rows-ext-2026-12-08.md` (sources, counts, the join, the
  labelling method, what was dropped and why).
- **Read first:** [[plan36-replay-2026-12-07]] `#method`, `#rows`, `#cue` and `#deviations`
  only; the M8 rubric `workflow/agents/m8-registry-prior.md` (R1-R11) and
  `workflow/agents/m7-prior-knowledge.md` (`#labels`).
- **Candidates,** none already among the original's 73 rows:
  1. ch-bsd findings with a `class` of `retrieval-miss` or `salience-miss`
     (`workflow/bullshit/findings/`), and registry rows already labelled so.
  2. Registry rows with no Prior label yet, newest first, whose defect an agent authored in
     the window where its brief or Agent call is kept (`workflow/agents/<name>.md` or the
     session transcripts under `~/.claude/projects/-Users-tholley-claude-tools-refmatrix/`,
     read-only).
- **For each candidate:** label its prior, reach and class by the M8 rubric (the earliest
  artifact that covered the defect before the author's dispatch); join its author (a name in the
  row, or the defect commit's subject to an Agent name, as the original did); set the cut (the
  author's dispatch). **Keep a row** when its class is `retrieval-miss` or `salience-miss`, it
  joins to an author with a cue (brief or Agent prompt), and its prior is a lesson the block
  could carry at the cut (a pool item then; else `NOPOOL:<why>` as the original marks it). Write
  each kept prior's gist by hand, as rep-365 did.
- **Stop** at 60 kept rows, or when the candidates run out; report how many exist if fewer than
  45. Record every label you were unsure of, with why, so the lead can spot-check 10.
- **Hard rules:** read-only against every live store, the memory dir and the transcripts
  (copies in your scratchpad only); commit only ids, labels, gists, counts. No filesystem
  search from `/`; never export `REFMATRIX_ROOT`. Token-conservative: targeted reads,
  `scripts/rmx-master` lookups, no subagents.
- **Orient first:** a memory recall on the M7 and M8 labelling; name what you found.
- **Ask (L562)** where the rubric is silent. Report once, in your final message: counts by
  source and class, the kept rows' ids, the unsure labels, and what you could not join.

limits: tool_calls=900 active_min=420

## Amendments {#amendments}

- **Ruling (ask: the brief's candidates give about 20 rows; the lead, 2026-12-08):** widen to
  (3) ch-bsd findings labelled `check-gap` or `pending (M7)` whose defect a subagent authored,
  and (4) forward registry rows (2026-11-26 on) a subagent authored that their writer labelled
  `check-gap`. Relabel each by the M8 rubric on its own evidence, never to reach a count: keep
  it only when the rubric gives `retrieval-miss` or `salience-miss` with a pool prior at the
  cut; a row the rubric keeps as `check-gap` stays out. Mark the source `BSD-RL` or `FWD-RL`,
  list every relabel as unsure with its rubric rule (R3, R5, R7) and why, and say in the doc
  how many relabels kept and how many stayed `check-gap`. The analysis will run on all rows and
  again without the RL rows.

- **Ruling (ask: add (5) the 13 split M7 rows; the lead, 2026-12-08):** yes, as a third
  labeller under M8, source `M7-ADJ`, each listed as unsure with both earlier labels and yours.
  The strict analysis runs without the `BSD-RL`, `FWD-RL` and `M7-ADJ` rows.
