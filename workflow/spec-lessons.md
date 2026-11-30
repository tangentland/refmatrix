---
gmd: "0.1"
id: spec-lessons
title: "Spec lessons: what earlier specs got wrong, each as \"a spec that does X → write Y\", by subject"
tags: [process, specs, spec-feedback, lessons, process-v2]
metadata:
  node_type: governance
  created: 2026-11-30
---

# Spec lessons {#root}

rel: implements -> [[process-v2#spec-feedback]]

A spec's deficiencies feed the next spec. This file is curated, not a log: `#general` holds at
most 10 lessons that apply to any spec, and each `#subject-<area>` section at most 8 for the
specs whose files lie in that code area. Each lesson reads "a spec that does X → write Y", with
how often it was seen and one example anchor. {#lead}

How it is kept ([[process-v2#spec-feedback]]): GREEN's summary has a `spec issues:` line; a
release or plan-completion ch-bsd finding names `spec` as its cause with the spec's anchor; a bug
row whose root cause is a spec carries `spec-gap: <kind>`; each names its subject. The lead folds
new items at the release, beside the flow report: a new lesson, or a count raised; a lesson seen
in two subjects moves to `#general`; a stale one is dropped. The user sees the changes in the
release go / no-go. `#general` is the `spec-lessons` skill that `ch-architect` preloads; a spec's
brief names its subjects and the architect reads those sections. {#upkeep}

## General {#general}

- **A spec written below a plan's feature level** (a mechanism for one review finding, a check
  for one breach) → specify at the feature level only, and choose the smallest mechanism that
  closes the gap; a smaller fix is a change or a bug fix, with no spec. Seen 1; example
  [[agent-brief-spec-1g]] (POP row 1g, dropped by L386 for the lead's merge read). {#g-level}

## Subject: memory {#subject-memory}

- **A spec that changes a behaviour another spec of the area already pins** → search the area's
  specs for the behaviour you change, and amend or name each one in your spec. Seen 1; example
  [[bsd-267-257fe8f6#b2]] (26.7's index against 26.3 AC-5: the older ACs were rewritten to pass).
  {#m-contradicting-specs}

## Subject: instructions and composition {#subject-instructions}

- **A spec whose ACs another in-flight task also touches** → name the other tasks in flight on
  the same files, and re-read the spec against master at the merge. Seen 1; example
  [[task-H1.c-composition-and-detection#ac-22]] (H1.c3's AC-22, made stale by fix-0900).
  {#i-stale-by-another-task}
- **A spec whose decision contradicts its own risks** → check every decision against the risks
  section before the spec is approved. Seen 1; example [[task-agent-start-context#d4]]
  (I1.g's D4, oldest first, against its risk 3, retry replaces; i1g-early-B1).
  {#i-decision-against-risks}

## Subject: store and daemon {#subject-store-daemon}

None yet.

## Subject: CLI {#subject-cli}

None yet.

## Subject: lanes and tests {#subject-lanes-tests}

- **A spec whose test list uses only made-up inputs** → have at least one test use an input
  observed in real use (a real log line, a real summary entry). Seen 1; example
  [[bsd-0900-r1-e01aaa82#b3]] (bug-418: the check's tests used `E none`, the real entry was
  `E none: …` with prose after it). {#t-real-input}

## Subject: retrieval {#subject-retrieval}

None yet.
