---
gmd: "0.1"
id: read-time-drift-2026-12-08
title: "Compute drift and relevance at read time, record only write-time anchors (a criticism of the tracking design, 2026-12-08)"
tags: [proposal, plan-36, adr-0009, curator, drift]
metadata:
  node_type: proposal
  created: 2026-12-08
---

# Drift at read time, anchors at write time {#root}

The user, 2026-12-08, passing on a criticism of the tracking implementation: "compute at read
time, not write time, wherever possible. Write-time metadata should be things that are (a)
cheap and (b) only knowable at write time (what code was the writer touching). Everything
derivable (drift, staleness, relevance to current prompt) should be computed at injection time
from the write-time anchors. This inverts their current design where the curator computes drift
in batch — that's what's clogging the queue." **Status: proposed, not ruled.** {#ask}

rel: amends -> [[refmatrix/adr-0009-context-pool-and-selection#amend-scope-drift]]
rel: amends -> [[refmatrix/adr-0009-context-pool-and-selection#curator]]
rel: amends -> [[plan-36-context-exposure#curator]]

## What is true today {#today}

- **The queue that is clogged** is the GMD curator spool (`.refmatrix/curator.spool`,
  `gmd_curator.py`): every curator-relevant file change is spooled until a `gmd-curator` agent
  drains it "to cross-link, surface drift, and crystallize". On 2026-12-08: 484 entries, 335
  spool files (207 unread), 249 changes since the last drain. Nothing drains it but an agent
  run, so it only grows, and SessionStart says so every session. {#today-spool}
- **ADR 0009's amendment (L589) half-agrees already.** S4 says drift is computed, never stored:
  the bridge keeps each anchor's current section hash and each matcher's and detector's hash,
  and select compares an item's `fp` with them for the items it sends. Two parts still run as a
  batch: the code re-find (does `<path>::<qualname>` still resolve, is the literal still in its
  body) and the matcher replay, both in the curator's sweep, at each release and on the lead's
  call. {#today-adr}
- **Write time carries judgment, not only anchors.** ADR 0009 `#curator` has the lead's curator
  run at every write path to classify (kind, form, typed scope from the closed topic list),
  match by mechanism, fold and promote. `at` and `fp` fit the criticism's rule; the scope
  classification does not, and it is the costly step. What code the writer was touching is not
  recorded automatically, though STM already has it (the session's tool events). {#today-write}
- **Nothing of plan-36's curator or scopes is built:** 36.1, 36.9 and 36.10 have approved specs
  only, so the design changes on paper. {#today-built}

## The change {#change}

1. **Write time records anchors only:** `at` (the writer's HEAD) and the code the writer was
   touching, taken from the session's STM (files and symbols edited or read since its last
   write), each with its `fp` (the locator literal and structural address, L583, L584). A
   typed scope stays allowed by hand; it is no longer required. {#change-write}
2. **Read time derives the rest, for the items select sends:** relevance is the overlap of an
   item's anchors with the event's cue (the touched path, the brief's files) through the graph;
   drift is the `fp` check against the current file (a literal-in-body test, milliseconds per
   item); staleness is helix's annotation. A drifted item is still sent, marked (S4 as is). The
   costly re-find (where a moved site went) runs only when the lead re-confirms an item. {#change-read}
3. **No batch on the write path:** the curator spool and its SessionStart nudge retire; the
   daemon's pass after the bridge keeps counting only what the store already holds. The
   curator verb stays as the lead's on-demand tool for content curation (fold, supersede,
   duplicates), not for drift. {#change-batch}
4. **Where it lands:** an ADR 0009 amendment (S3, S4, `#curator`), 36.9's and 36.10's specs
   re-cut by their architect, and a small change retiring the spool. {#change-where}

## The measurement that gates it {#measure}

The user, 2026-12-08: "Measure: they have a replay harness (36.5, 46 items). Run: baseline
injection vs. scoped injection vs. scoped+stale-marked injection. If scoping doesn't measurably
improve the 46-item block, the whole effort is speculative." rep-scope (brief on its branch `rep-scope`, `d6da7892`) runs it on
[[plan36-replay-2026-12-07]]'s harness under a pre-registered rule: scoping counts only if the
scoped block holds more priors than the unscoped one with paired McNemar p < 0.05 at 2 or 4 KB.
The original already found that the 11 rows the scoped block reaches share 8 cross-cutting
lessons in the top 24 by strength, so an unscoped block may reach most of them. If scoping
fails the rule, plan-36's scope work (36.9, 36.10) and this proposal's anchors stop at the
measurement, and only the spool's retirement stands on its own. {#measure-body}

**Outcome (2026-12-08):** the gate failed its rule ([[plan36-scope-baseline-2026-12-08#verdict]]): scoped 11 and 13 of 46 against unscoped 6 and 8, p 0.125 and 0.180; stale marks change no reach. Under L614 the anchors are not built; the spool's retirement still stands on its own. {#measure-outcome}

## Open questions {#questions}

- **Q1.** Adopt the change whole, or keep write-time scope classification as well (both the
  anchors and the typed scope)? The lead recommends the anchors alone, with a hand-given scope
  optional: the classification is the costly judgment the criticism names, and the anchors are
  what the read-time overlap needs. {#q1}
- **Q2.** The spool's 249 pending changes: drop them with the spool (the read-time checks cover
  what they were for), or drain them once by an agent run first? The lead recommends dropping
  them: they ask for cross-links and drift, which the read-time path supplies. {#q2}
