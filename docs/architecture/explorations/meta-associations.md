---
gmd: "0.1"
id: exploration-meta-associations
title: "Exploration: seven candidate meta-level associations, measured on existing logs before any is built (M4, Q84 = a)"
tags: [exploration, measurement, m-lane, retrieval, associations, recall]
metadata:
  node_type: exploration
  status: provisional
  created: 2026-11-25
---

# Exploration: candidate meta-level associations, measured first {#root}

**Date:** 2026-11-25
**Status:** Measured, provisional until reviewed. The pre-registration ([[#prereg]]) was committed
alone at `82fb7997` before any result was computed; results, deviations and limits follow it.
**Motivation:** The weights carry ingest structure only, and the measured ceiling is recall, not
ranking. The user chose to measure seven candidate associations on the logs already on disk before
building any (Q84 = a, L252). Brief: [[agent-brief-meta-assoc-measure]].

rel: implements -> [[agent-brief-meta-assoc-measure]]
rel: derives-from -> [[measurement-task-21.5-usage-weight-2026-11-13]]
rel: derives-from -> [[measurement-task-21.5-r12-pilot-2026-11-13]]
rel: depends-on -> [[plan-of-plans#questions]]

## Pre-registration {#prereg}

Written after counting what the logs hold (volumes and record shapes only) and before computing
any reach, rate or AUC. Nothing below changes after the pre-registration commit; a deviation is
reported as a deviation in the results. {#prereg-note}

### Data {#data}

Read-only APFS clones (`cp -c`) under a short `mkdtemp()` root, `chmod a-w`, deleted at the end:
the dev store's `recall-events.jsonl` (2026-10-20 → 11-25), `query.log`, `stm/`, `sessions/`,
`catalog.read.duckdb` (DuckDB `read_only=True` under `.venv-eval`); the project's Claude Code
transcripts (13 main sessions 2026-11-03 → 11-25 plus their `subagents/`); the curated memory
dir; `git log` of `master` at `6cc9e265`; `workflow/bug_registry.md`. The doc carries counts,
rates, intervals and hashed ids only. {#data-sources}

### Common definitions {#defs}

- **Thread.** One transcript stream: the main loop of a session, or one subagent. Tool calls are
  ordered by transcript timestamp within a thread. Primary analyses use the main loop; subagent
  rows are reported as a separate stratum.
- **File key.** A touched or retrieved item normalised to one key: a repo file as its
  repo-relative path (dev-tree, `~/refmatrix` and `/Volumes/littlebig/<clone>/` prefixes
  stripped); a memory file as `memory/<stem>`. Anything else (concept terms, subjects, scratch
  files, tool-result files) has no key and is never gold.
- **Retrieved keys of a query.** The keys of every `retrieved` or `delivered` row of its
  `query_id`: memory rows by name; code rows by the path before `::`; doc rows by name or path;
  concept rows only when the name is a GMD `doc-id#anchor` that resolves to a file. Term concepts
  and subjects carry no key (the r12 pilot: 0/64 C+I on them).
- **Touch.** In a thread: `Read` / `Edit` / `MultiEdit` / `Write` / `NotebookEdit` of a
  `file_path`, or a Bash command token that is a path resolving to a repo or memory file
  (`bash_path`), or `rmx context <X>` / `rmx-master context <X>` whose `<X>` names a file key.
  Never bare names (`bash_name` was 0/46 CAUSED).
- **Query unit and window.** One `query_id`. Hook queries (`scan_prompt`, `prompt_recall`,
  `session_start`, `precompact`) are joined to the main loop by session and time; their window is
  the next 10 main-loop tool calls, ending early at the next user prompt. Agent queries
  (`context`, `recall`) are joined to the Bash call that issued them (same session, nearest call
  at or before the event); their window is the next 10 calls in that thread.
- **Gold.** A key touched in the window that the thread did not touch in its previous 200 tool
  calls (a new touch; re-touches are a reported stratum, not the primary). A gold is **missed**
  when it is not among the query's retrieved keys. A touch is proximity, not use (r12 pilot
  [[measurement-task-21.5-r12-pilot-2026-11-13#verdict]]); every reach is therefore read
  against the controls below, never alone.
- **Split.** Time-ordered. For each candidate, T* is the 60th percentile of its evaluation units'
  timestamps; associations are fitted only on evidence strictly before T*, evaluated on units at
  or after T*.
- **Reach@k.** The candidate's top-k ranked keys for the unit's cue contain the gold; k ∈ {5, 10,
  20}, primary k = 10. **False-reach@10** = the share of the top-10 keys not touched in the
  window (1 − precision@10), averaged over units.
- **Controls (every recall candidate).** (a) *popularity*: the top-k keys by new-touch count
  before T*, the same list for every unit; (b) *placebo*: the candidate applied to the cue of a
  random held-out unit from another session (`random.Random("m4-<candidate>")`). **Lift** =
  reach@10(candidate) − max(reach@10(popularity), reach@10(placebo)).
- **Intervals.** Wilson 95% for proportions; lift by paired bootstrap over units (2,000
  resamples, seed `m4`), plus a session-cluster bootstrap as a sensitivity row where the units
  come from ≥ 5 sessions. AUC by the Mann-Whitney statistic with a bootstrap interval.
- **Volume.** Evidence units per week over the last 14 days of data (2026-11-11 → 11-25).
- **Underpowered.** A candidate with fewer than 30 held-out evaluation units (or fewer than 15
  positive outcomes for 5, or 100 flagged deliveries for 6) is "measure more" whatever its point
  estimate.

### Bands for the recall candidates (1-4) {#bands-recall}

Applied in this order:

1. Underpowered → **measure more** (collect, then refit on the same split rules).
2. Lift ≥ 10 pp, its 95% lower bound ≥ 3 pp, false-reach@10 no worse than the best control's
   + 5 pp, and volume ≥ 20 evidence units a week → **build** as its own linkage (never folded
   into `mentions.weight`).
3. Lift < 3 pp, or its 95% upper bound < 5 pp → **drop**.
4. Otherwise (a real but small or uncertain lift, or a large lift on too little volume) →
   **measure more**.

{#bands-recall-list}

### Per candidate: metric, cue, split, control {#per-candidate}

1. **Search-resolution bridge (query → file).** Units: held-out query units with a missed gold,
   all channels, primary = main loop. Association fitted on train missed pairs: query term t →
   gold F, `score(F | q) = Σ_{t ∈ q} idf(t) · c(t, F) / (c(t) + 2)`, terms with c(t) ≥ 2 only;
   query terms = the prompt (hook queries) or the `rmx context` argument (agent queries),
   tokenised and filtered by `scan._PROMPT_STOPWORDS`. Bands [[#bands-recall]]. Reported
   strata: channel group (push: hook; pull: agent), re-touch gold, subagent threads.
2. **Co-change (file ↔ file).** Commits on `master` before T* touching ≤ 30 files;
   `cc(a, b)` = commits touching both, `score(F | cue) = Σ_{a ∈ cue} cc(a, F) / (n(a) + 1)`.
   Units and gold: candidate 1's held-out missed new-touch golds that are repo files. Primary cue:
   the query's retrieved keys (top 10 by rank), the product's path (association expands what
   retrieval found). Secondary cue: the thread's last 3 touched keys before the query. Bands
   [[#bands-recall]]. Symbol ↔ symbol co-change is out of scope (reported as not measured).
3. **Error → fix (signature → files).** Cues: tool results with `is_error` true in the
   transcripts (the STM ring stores no tool output), normalised to a signature: exception or
   first error line, digits, paths, quoted strings and hex collapsed, first 120 chars. Units: a
   held-out error followed in the same thread, within 20 calls, by an `Edit` / `MultiEdit` /
   `Write` of a repo file (the fix gold); missed = the gold not retrieved by any query in that
   window. Association: train signature → fix-file counts, exact signature match. Controls as
   above (popularity = files most edited after errors in train). Bands [[#bands-recall]]. Second
   leg, reported with the same bands: held-out `bug_registry.md` rows whose symptom has token
   Jaccard ≥ 0.5 with a train row, reach = the train row's files cover a file of the new row.
4. **Decision provenance (file → ruling).** Commit bodies citing `L\d+`, `Q\d+`, `bug-\d+`.
   Association: train commits' touched files → cited ids, `score(id | files) = Σ_f c(f, id) /
   (n(f) + 1)`. Units: held-out commits citing at least one id already cited before T*; cue = the
   commit's touched files; gold = those re-cited ids. Popularity = most-cited ids in train;
   placebo = the files of a random held-out commit. Bands [[#bands-recall]]. Also reported: the
   share of held-out citations that re-cite a pre-T* id (the evidence the association can use).
5. **Staleness (memory ↔ the code it names).** Memories with repo paths in their body. Churn =
   commits touching the named files in the 7 days after the memory's `updated:` (else
   `created:`); outcome = the memory is the target of a `supersedes` or `amends` edge from a
   memory created 7 to 35 days after that date. Only memories with 35 days of follow-up enter.
   Split by the memory's date; the threshold (churn ≥ median of train positives) fitted on train.
   Metric: held-out AUC of churn, and the outcome rate above vs below the threshold. Control:
   the outcome rate of memories naming no repo path; placebo churn = churn of the same number of
   random repo files. Bands: underpowered (< 15 positives) → measure more; AUC ≥ 0.70 with lower
   bound ≥ 0.60 → build (as a staleness flag on delivery, demote-only); AUC < 0.60 or upper bound
   < 0.65 → drop; else measure more.
6. **Corrections (delivered → contradicted, demote-only).** A delivered item with a key is
   *flagged* before T* when any of: (S1) the next user prompt of the session is a correction
   (pre-registered lexicon: starts with `no`, `wrong`, `that's not`, `not what`, `stop`,
   `don't`, `undo`, `revert`, `incorrect`, `you're wrong`); (S2) it is a memory that is the
   target of a `supersedes`/`amends` edge from a memory created before T*; (S3) its file was
   changed by a commit whose subject starts `Revert` within 7 days after the delivery. Metric on
   the product path: among held-out deliveries, the touch rate (gold-style, either new or
   re-touch) of flagged items vs unflagged items: RR = touch(flagged) / touch(unflagged);
   precision as a negative = 1 − touch(flagged), read against 1 − touch(unflagged). Also
   reported: the share of deliveries that were already superseded at delivery time (S2's
   prevalence). Bands: underpowered (< 100 flagged held-out deliveries) → measure more; RR ≤ 0.5
   with upper bound < 0.8 → build (demote-only); RR ≥ 0.8 or the interval includes 1 → drop;
   else measure more. Reported per signal S1, S2, S3 and pooled.
7. **Read depth (cue → anchor).** Partial reads: `Read` with `offset`/`limit`, and Bash
   `sed -n 'a,bp' <file>` (the main loop's common read form), on files of ≥ 300 lines. Line
   ranges are mapped to GMD heading sections of the file as of the last commit before the read
   (`git show`), falling back to the clone's current file when the path is not in git. Train:
   anchor read counts per file. Metric (held-out reads of files with ≥ 5 train reads): the share
   of reads whose range falls inside the file's train top-3 anchors; control = the share expected
   if reads fell on sections in proportion to their size. Payload: bytes of the anchor sections
   covering the read vs bytes of the whole file, and coverage (the sections hold ≥ 90% of the
   read's lines). Bands: underpowered (< 30 held-out reads) → measure more; top-3 share ≥ 0.6,
   ≥ 2× its control, median payload cut ≥ 50% at coverage ≥ 0.9 → build; top-3 share < 1.5× its
   control or coverage < 0.7 → drop; else measure more.

{#per-candidate-list}

### Not re-run (known negatives) {#known-negatives}

More graph hops, PRF, term cliques, the phrase layer and usage-weighted term scores are measured
negatives (`project_retrieval_negatives_2026_09`, `project_structural_signal_lead_wins`,
[[measurement-task-21.5-usage-weight-2026-11-13#verdict]]). The `eval/production` harness and
MemAware Layer A replay corpora without the transcripts' touch timelines, so the recall
candidates are measured on the logged product path (the queries the hooks and the agent really
ran) instead; the results say where that differs from the harness. {#known-negatives-note}

## Results {#results}

Scripts: `workflow/measurements/meta-associations-2026-11-25/` (`m4_common.py` loads; one script
per candidate). Run 2026-11-25 on the copies named in [[#data-sources]]; the copies were deleted
after the run. Counts and rates only. {#results-scripts}

### The join, before any candidate {#join}

1,852 query units in `recall-events.jsonl` carry at least one row; 1,807 join a transcript (43 are
in two sessions with no transcript, 2 agent queries have no matching Bash call). By group: push
(hook) main loop 1,642, pull (agent) main loop 149, pull in a subagent 16. Hook queries never
reach subagents. 734 units have a new-touch gold in their window; of the 1,572 new-touch golds,
the query itself had retrieved **43 (2.7%)**. The missed set is therefore almost every new touch;
read [[measurement-task-21.5-r12-pilot-2026-11-13#verdict]] before taking a touch as use. {#join-counts}

T* per candidate (UTC): C1 2026-11-15 03:13, C2 11-15 03:21, C3 errors 11-14 08:50, C3 bug rows
11-10 19:50, C4 11-14 20:59, C5 2026-09-16 (memory dates), C6 11-15 10:30, C7 11-15 01:58. The
held-out query units of C1, C2 and C6 come from 4 sessions, so the session-cluster bootstrap was
not run for them ([[#defs]]: it needs ≥ 5). {#split-dates}

### One line per candidate {#verdicts}

| # | candidate | metric (held-out) | result, 95% interval | band | action |
|---|---|---|---|---|---|
| 1 | search-resolution bridge | reach@10 of missed new-touch golds, n = 289 units | 0.055 [0.034, 0.088]; popularity 0.173, placebo 0.062; **lift −11.8 pp [−17.3, −6.2]** | drop | drop |
| 2 | co-change, cue = retrieved | same units, repo-file golds, n = 274 | 0.022 [0.010, 0.047]; popularity 0.120, placebo 0.015; **lift −9.9 pp [−13.9, −5.8]** | drop | drop as a recall bridge |
| 3 | error → fix (transcript errors) | reach@10 of the fix file, n = 93 | 0.043 [0.017, 0.105]; popularity 0.086, placebo 0.011; **lift −4.3 pp [−8.6, −1.1]** | drop | drop |
| 3b | error → fix (bug rows) | matched-row files reach the new row's files, n = 114 | 0 of 114 rows match a train row at Jaccard ≥ 0.5; popularity 0.447; **lift −44.7 pp [−54.4, −35.1]** | drop | drop |
| 4 | decision provenance | reach@10 of a re-cited id, n = 99 commits | 0.172 [0.110, 0.258]; popularity 0.152, placebo 0.051; **lift +2.0 pp [−5.1, +10.1]** | drop | drop; L-row stratum below |
| 5 | staleness | AUC of 7-day churn → superseded/amended 7-35 days later | **0.337 [0.174, 0.523]** on 2 positives of 45 | measure more (underpowered) | wait for follow-up; see [[#c5]] |
| 6 | corrections (demote-only) | RR = touch(flagged) / touch(unflagged), held-out deliveries | pooled **0.20 [0.00, 0.56]** (n flagged 1,134); stratified to memories, S2 **1.96 [0.18, 20.9]** | build as pre-registered; overturned by stratification | drop the use-based signal; see [[#c6]] |
| 7 | read depth | held-out partial reads of large `.md` inside the file's train top-3 anchors, n = 120 | **0.300 [0.225, 0.387]** vs size control 0.285 (1.05×); coverage ≥ 0.9: 0.300 | drop | drop |

{#verdicts-table}

Volume (evidence a week, 2026-11-11 → 11-25): C1 252 missed-pair units (about half that in
distinct prompts: two hook channels per prompt); C2 644 commits of ≤ 30 files, 238 evaluation
units; C3 80 error → fix episodes, 62 new bug rows; C4 493 citing commits, 50 re-citing units; C5
27.5 new memories, 13.5 `supersedes`/`amends` edges; C6 5,716 keyed deliveries, 3.0
correction-followed units; C7 391 partial reads of large `.md` files (1,908 of all files). Volume is
not what failed any candidate except 5 and the S1 leg of 6. {#volume}

### Candidate 1: search-resolution bridge {#c1}

Fitted on 432 train units with a missed new-touch gold (1,797 usable terms); 217 of the 289
held-out units carry at least one usable term. In sample the scorer reaches 0.72 of its own train
golds (a check that it works, not a result); held out it reaches 0.055, below the placebo. 61% of
held-out missed golds were never a train gold at all, which caps any term → file memory. Strata,
reach@10 and lift: push 0.059, −10.2 pp [−15.7, −4.7] (n 255); pull 0.029, −23.5 pp (n 34);
subagent 0 of 14; re-touch golds 0.127 vs popularity 0.493, −36.6 pp. Sensitivity (not
pre-registered): one unit per prompt window, n 134, −10.4 pp [−17.9, −3.0]; removing the
retrieved keys from every ranking changes nothing. False-reach@10: 0.967 (popularity 0.937). {#c1-detail}

### Candidate 2: co-change {#c2}

1,949 train commits of ≤ 30 files (of 2,855 on master). Only 125 of 274 held-out units have a
retrieved cue with any co-change history. The secondary cue (the thread's last 3 touched files)
reaches 0.055, lift −6.6 pp [−10.9, −1.8]. Co-change itself generalises: in held-out commits, one
file's top-10 co-change list holds another file of the same commit 0.605 [0.570, 0.640] of the time
(750 cues over 346 commits). It predicts what changes together, not what the agent opens after a
retrieval miss. {#c2-detail}

### Candidate 3: error → fix {#c3}

642 tool errors in the transcripts (540 in subagents), 235 followed within 20 calls by a repo-file
edit; 232 of those fixes were missed by every query in the window (subagents receive no hook
queries). 0.688 [0.588, 0.773] of held-out errors repeat a train signature, but most repeats are
harness errors (unread-file edits, hook and permission denials): with those removed (n 39) the
association reaches 0 of 39, popularity 3. Bug rows: symptoms are long prose and no held-out row
reaches Jaccard 0.5 with a train row; post hoc, Jaccard ≥ 0.15 matches 21 rows and reaches 6 of 114,
and the nearest train row at any similarity reaches 26 of 114, against popularity's 51. {#c3-detail}

### Candidate 4: decision provenance {#c4}

1,407 of 2,855 commits cite an L, Q or bug id. Only 0.145 [0.125, 0.167] of held-out citations
re-cite an id cited before T*: most citations name a ruling made that day. On the 99 re-citing
commits the association ties popularity. Post-hoc strata, each underpowered: re-cited L-rows 4 of
11 (popularity 1), re-cited Q ids 3 of 11 (popularity 1), bug ids 15 of 84 (popularity 15). The
L/Q stratum is the only positive point estimate in this run: 22 units in the 10.5 held-out days
(about 2 a day), so it could reach 30 held-out units within weeks if it were pre-registered as its
own candidate. {#c4-detail}

### Candidate 5: staleness {#c5}

430 memory files, 155 naming a repo file, 162 `supersedes`/`amends` edges onto 117 targets. The
35-day follow-up admits only memories dated before 2026-10-21, and most edges are from November, so
the split holds 50 train memories (3 positives) and 45 held-out (2 positives). Held-out AUC 0.337
[0.174, 0.523]; placebo churn 0.442; outcome rate naming no file 4 of 78, naming files 2 of 45. Six
memories superseded within 7 days were counted negative (the literal reading). November's
memories, which carry most of the 13.5 edges a week, enter only once they have 35 days of
follow-up, from late December 2026. {#c5-detail}

### Candidate 6: corrections {#c6}

18,183 keyed deliveries over 1,747 query units; held-out 7,284. Flags fitted before T*: S1 36
items (from only 8 correction-followed units in the whole log), S2 117 memories, S3 none (master
has no `Revert` commit). Held-out touch: S1-flagged 0 of 214, unflagged 55 of 7,070 (RR 0; Wilson
bounds on the ratio [0.00, 2.95], so the interval includes 1: drop); S2-flagged 2 of 938 vs 53 of
6,346, RR 0.26 [0.00, 0.70] (query-cluster bootstrap; Wilson bounds [0.05, 1.21]); pooled 0.20
[0.00, 0.56]. As pre-registered, S2 and pooled read "build". The review rule says stratify: S2
flags only memories, and held-out memory deliveries are touched 5 of 3,692 against 50 of 3,592 for
repo files. Within memories, S2's RR is 1.96 [0.18, 20.9]. The effect is the item kind, not the
flag. A memory's body is delivered inline, so a later file touch cannot see whether it was used:
the product-path metric is blind exactly where S1 and S2 flag. {#c6-detail}

Prevalence, reported as asked: of 8,016 memory deliveries in the logged queries, 374 (4.7%) were
already the target of a `supersedes` edge when delivered and 1,628 (20.3%) of an `amends` edge
only; 304 of 1,567 query units that delivered a memory (19.4%) delivered at least one superseded
memory. Superseded-at-delivery is a deterministic fact the store holds, not an association to
learn; whether to filter it is a separate question for the lead. {#c6-prevalence}

### Candidate 7: read depth {#c7}

6,983 partial reads with a file key (6,519 of them `sed -n`), 522 in the main loop; 1,727 on
markdown or memory files, 927 of those on files of ≥ 300 lines (112 files). Held-out reads of files
with ≥ 5 train reads: 120 over 18 files, 46 of them on one file. Top-3 anchors by train frequency
hold 0.300 of held-out reads; the size control is 0.285. Train concentration is low too: a
file's top 3 sections take a median 0.448 of its section hits. Reads are narrow (median 2
sections), and the sections a read actually overlaps are a median 0.116 of the file's bytes, an
oracle cut of 0.884; per-file popularity does not find those sections, so the cut needs a cue that
predicts the section, which this candidate did not have. {#c7-detail}

### The strongest baseline was not a candidate {#popularity}

The popularity control, one fixed list of the files most often newly touched before T*, reaches
0.173 of C1's held-out units (any missed gold in its top 10). For comparison on a different
denominator, the queries themselves had retrieved 2.7% of all new-touch golds. It beat every recall
candidate. It was a control, not a candidate, so no
band applies; whether a pre-registered "hot files" candidate is worth measuring is for the lead.
How much of it is a few hub files touched every session (the train top 10 hold 0.198 of train
golds) was not measured further. {#popularity-note}

## Deviations from the pre-registration {#deviations}

1. **C3 signature normaliser.** The first run picked `Exit code N`, the first line of every failed
   Bash result, as the signature, collapsing 288 of 642 errors into one; the normaliser now skips
   that line (237 distinct signatures). The lift was −4.3 pp in both runs.
2. **C7 scope.** GMD sections exist only in markdown; the first run also counted `.py` files (their
   `# comment` lines parsed as headings). Primary is now `.md` and memory files. The all-files run:
   0.438 inside top-3 vs control 0.479 (0.91×), the same band.
3. **C6 intervals and stratum.** The query-cluster bootstrap degenerates to [0, 0] when a flagged
   arm has no touch, so Wilson-bound ratios are reported beside it; the kind stratum was added under
   the review rule (stratify) and decides the action.
4. **C4.** No file cap on commits (the pre-registration set none); T* is the 60th percentile of
   citing commits, since re-citing units exist only once T* is fixed.
5. **Not pre-registered, reported as sensitivity only:** C1/C2 one unit per prompt window and
   retrieved-keys-excluded rankings; C3 code-errors-only stratum and the bug-row Jaccard sweep; C4
   id-kind strata; C5 the feedback/project/reference stratum (n 18, AUC 0.484).

{#deviations-list}

## What could not be measured, and why {#not-measured}

- **Use.** Every recall gold is a touch, which is proximity ([[#join-counts]]). No pairs were
  labelled in this run.
- **Tool outputs in the STM ring.** The ring stores no tool output; C3 used the transcripts (13
  sessions, 2026-11-03 → 11-25) instead. Recall events before 2026-11-09 have no transcript.
- **Symbol ↔ symbol co-change.** Out of scope as pre-registered.
- **S3 reverts.** Master has no `Revert` commit.
- **Use of delivered memories.** Inline delivery leaves no touch to observe (C6).
- **C5 at power.** 2 held-out positives; the 35-day follow-up excludes the month with most edges.
- **Session clustering for C1, C2, C6.** The held-out units come from 4 sessions.
- **`eval/production` and MemAware Layer A.** They replay queries without the transcripts' touch
  timelines, so they cannot score a post-miss touch; the logged product path was used instead.

{#not-measured-list}

## Pre-registration: candidate 8, activity mode {#prereg-c8}

Added to the brief by L253 (Q87 = a) after the seven above were measured. Written before any
candidate-8 result was computed; committed alone as the second pre-registration. The first
pre-registration ([[#prereg]]) stands unchanged. Known before writing: the record shapes, that the
STM ring stores local wall-clock times (America/Los_Angeles) and holds subagent tool events mixed
with the main loop's, and C6's finding that memory use is invisible to touches. {#prereg-c8-note}

rel: implements -> [[agent-brief-meta-assoc-measure#candidates-list]]

### Question and data {#c8-question}

Does the agent's activity mode, read from the STM ring at query time, change how likely a
delivered item of a given kind is to be used, by more than kind alone and more than popularity
alone? Clusters existing is not the test. Data: fresh `cp -c` copies of the STM rings,
`recall-events.jsonl`, the transcripts with their `subagents/*.meta.json`, and the memory dir;
deleted after the run. {#c8-question-text}

### Mode features {#c8-features}

- **Ring event categories (7):** `read`, `search`, `edit`, `bash`, `test`, `agent`, `other`.
  `Read` → read; `Edit`/`MultiEdit`/`Write`/`NotebookEdit` → edit; `Bash` by its command: `test`
  when it runs `pytest` or `lane-mini.sh`/`lane-local.sh`; else by the first word after stripping
  `cd … &&`, `VAR=value`, `timeout N`, `nice`, `sudo -u X`: `search` for `grep`, `rg`, `rmxgrep`,
  `find`, `ls`, `tree`, and `rmx`/`rmx-master` `context|grep|query|search|neighbors|where|locate|
  memory recall|memory search`; `read` for `cat`, `sed`, `head`, `tail`, `less`, `wc`, `awk`,
  `jq`, `diff`; else `bash`. `Agent`, `SendMessage`, `Task*` → agent; `Grep`/`Glob` and the
  read-only refmatrix MCP tools → search; ring kinds `git`, `say`, `input`, `reason` and anything
  else → other. The STM ring records no `Agent`/`SendMessage` call, so `agent` is folded into
  `other` for every window (the ring cannot see it; a limit, not a choice).
- **Window:** the last 20 ring events of the session at or before the moment; the feature is the
  six category shares.
- **Clusters:** k-means (k-means++, `random.Random("m4-8")`, 20 restarts) on train windows (one
  per ring event before T*, at most 20,000 sampled), k ∈ {3, 4, 5, 6} chosen by mean silhouette on
  a 3,000-window train sample. Held-out windows take the nearest centroid.

{#c8-features-list}

### Labels and lag (descriptive and banded) {#c8-labels}

- **Labels:** each subagent thread's calls, categorised the same way, give sliding 20-call
  windows assigned to the nearest centroid; per `agentType`, the share of its windows in its modal
  cluster, and the normalised mutual information between `agentType` and cluster. Descriptive.
- **Lag:** synthetic switches between labelled threads: pairs (A, B) of subagent threads with ≥ 40
  calls whose modal clusters differ; sequence = last 20 calls of A, then the first 40 of B; lag =
  B calls until the window's cluster first equals B's modal cluster, censored at 40. Median and
  IQR over up to 500 pairs (`random.Random("m4-8-lag")`).
- **Labelled pilot leg:** the 2026-11-13 R12 pilot's pair labels lived in that session's scratchpad
  and are not on disk (searched 2026-11-25); not measured.

{#c8-labels-list}

### Use test on the product path {#c8-use}

- **Units:** deliveries (query unit × delivered key), joined to touch windows exactly as C6;
  `touched` = the key is touched in the query's window. Mode = the cluster of the session's ring
  window at the query time. T* = the 60th percentile of delivery times; models are fitted on
  deliveries before T*, scored on deliveries at or after it.
- **Kinds:** `memory` (`memory/…`); `ruling` (`workflow/plan-of-plans.md`); `bug row`
  (`workflow/bug_registry.md`); `doc` (other `.md`); `code` (everything else). Primary analyses
  exclude `memory` (its use cannot be seen as a touch, C6); memory rates are reported only.
- **Models:** M0 kind-only `(t_k + 0.5) / (n_k + 1)`; M1 kind × mode, shrunk to M0 with prior
  strength 20: `(t_km + 20·M0_k) / (n_km + 20)`; P0 popularity = the key's count of touched train
  windows; P1 = `(P0 + 1) · M1 / M0` (popularity re-weighted by mode).
- **Metrics:** held-out AUC of each model for `touched`; Δ1 = AUC(M1) − AUC(M0) (mode vs no
  mode), Δ2 = AUC(P1) − AUC(P0) (mode vs the popularity baseline; the lead's added control).
  Bootstrap over query units, 2,000 resamples, seed `m4`. Heterogeneity: Pearson χ² of touched ×
  mode within each kind, summed over kinds, against 1,000 permutations of mode within kind (it
  includes mode's main effect; the Δs decide). Effect size: per kind, the max / min use rate
  across modes with ≥ 50 deliveries, Wilson-bounded.
- **Secondary outcome:** explicit `used` rows of `recall-events.jsonl` (125, from `context` by
  name, focus notes, memory get by name) counted by kind × mode. Descriptive.

{#c8-use-list}

### Bands for candidate 8 {#c8-bands}

Applied in this order:

1. Fewer than 30 touched held-out deliveries of non-memory kinds, or fewer than 3 modes with ≥ 100
   held-out deliveries → **measure more**.
2. Δ1 ≥ 0.03 and Δ2 ≥ 0.03, both 95% lower bounds > 0, heterogeneity p < 0.01, median lag ≤ 10
   events → **build** (a mode-aware kind prior as its own signal, never folded into
   `mentions.weight`).
3. max(Δ1, Δ2) < 0.01, or both 95% upper bounds < 0.02 → **drop**.
4. Otherwise → **measure more**.

{#c8-bands-list}

Volume: held-out-style evidence a week over 2026-11-11 → 11-25 (deliveries, ring events). {#c8-volume}

## Results: candidate 8, activity mode {#c8-results}

Script `cand8_activity_mode.py`, run 2026-11-25 on fresh copies (deleted after); output in
`run-output-c8-2026-11-25.txt`. Pre-registration `183c9e9c`. {#c8-results-note}

| # | candidate | metric (held-out) | result, 95% interval | band | action |
|---|---|---|---|---|---|
| 8 | activity mode | AUC gain of a kind × mode prior over kind alone (Δ1) and of popularity × mode over popularity (Δ2); non-memory deliveries, n = 3,595, 46 touched | **Δ1 +0.089 [+0.014, +0.166]**; **Δ2 −0.001 [−0.073, +0.061]** (AUC: kind 0.660, kind × mode 0.750, popularity 0.797, popularity × mode 0.796); heterogeneity p 0.059 | measure more | do not build; mode adds nothing over the popularity baseline |

{#c8-table}

- **Clusters.** 63,544 ring events in 71 sessions. Silhouette picked k = 3 (0.274; k 4-6 at
  0.215-0.234). Centroid shares: mode 0 bash-heavy (bash 0.54), mode 1 read/search (read 0.35,
  search 0.24), mode 2 non-tool-heavy (other 0.40, the ring's say/input/reason/git events). Every
  mode appears in all 4 held-out sessions.
- **Labels.** 331 labelled subagent threads, 173 `agentType` values; the five largest types sit
  in mode 1 for 0.68-0.81 of their windows; NMI(agentType, mode) 0.077. The modes separate
  "reading" from "running" and "talking", not one role from another.
- **Lag.** 500 synthetic switches: median 6 events, IQR [1, 12], 16 censored at 40.
- **Use by kind × mode** (held-out touched / delivered): doc 2/654, 10/751, 5/1,794 (mode 1 vs
  mode 2: 4.78, Wilson bounds [1.11, 20.4]); code 3/51, 1/74, 3/86; ruling 1/11, 4/27, 8/44; bug
  row 2/24, 1/23, 6/56; memory 0/806, 0/849, 5/2,031. Heterogeneity within kind: χ² 15.3,
  permutation p 0.059.
- **Bands, in order.** Not underpowered (46 touched ≥ 30; 3 modes ≥ 100). Build fails on Δ2. Drop
  fails (Δ1 ≥ 0.01, its upper bound 0.166). → measure more.
- **Secondary outcome.** Of 125 explicit `used` rows, 112 carry no file key; the 13 with one are 1
  doc and 12 memories, too few to read by mode.
- **Volume.** 5,720 deliveries with a mode a week; 12,196 ring events a week.

{#c8-results-list}

Could not measure: the 2026-11-13 pilot's labels (not on disk); the `agent` category (the STM
ring records no `Agent`/`SendMessage` call); session clustering (4 held-out sessions). {#c8-not-measured}

## M5: the popularity prior {#m5}

Brief [[agent-brief-m5-popularity-prior]] (Q89 = a, L254). In M4 the popularity control beat
every recall candidate ([[#popularity]]); M5 measures it as a pre-registered candidate.

rel: implements -> [[agent-brief-m5-popularity-prior]]
rel: derives-from -> [[measurement-injection-already-held-2026-11-13]]

### Pre-registration {#m5-prereg}

Written before any M5 result was computed; committed alone. Known before writing: M4's results,
the record shapes, and that `scan_prompt` delivers a median 21.5 items a query (IQR 10-30),
each with a `bytes` value. {#m5-prereg-note}

- **Data.** Fresh `cp -c` copies of `recall-events.jsonl`, the STM rings, the transcripts with
  `subagents/`, the memory dir; deleted after the run. One project (refmatrix): "per project" is
  this store only; no second project is measured.
- **Joins and split.** M4's `m4_common.py` and `build_units` unchanged (thread, file key, touch,
  window, new-touch gold, [[#defs]]). T* is fixed at M4's C1 value, 2026-11-15 03:13:18 UTC;
  held-out = units at or after it, through the copy time.
- **Units.** `scan_prompt` query units. Q1 gold: new-touch golds the unit's own `scan_prompt`
  query did not retrieve. Q2 gold: all new-touch golds in the window.
- **The prior.** `P_W(t)` = keys ranked by the number of new touches (a key's first touch by a
  thread within that thread's previous 200 calls; main loop and subagents) in the W days strictly
  before t; W ∈ {3, 7, 14}. Ties by key. W* is chosen on train units (best reach@10, ties to the
  smaller W) and reported on held-out with the other two W beside it. M4's fixed list (train
  missed golds before T*) is reported as the reference.
- **Controls.** *Chance*: k keys drawn uniformly from the keys newly touched in the W* days before
  t (`random.Random("m5")`); *time placebo*: `P_W*` computed at the time of a random held-out unit
  from another session (`random.Random("m5-time")`).

{#m5-prereg-defs}

#### Q1: reach of what scan-prompt missed {#m5-q1}

Metric: reach@10 of missed golds (k ∈ {5, 10, 20} reported); lift = reach@10(P_W*) −
reach@10(chance), paired bootstrap over units (2,000, seed `m5`). Recency value = reach@10(P_W*) −
reach@10(time placebo). Bands: fewer than 30 held-out units → measure more; lift ≥ 10 pp with
lower bound ≥ 5 pp → **pass** to Q2; lift < 3 pp or upper bound < 5 pp → **drop** (Q2 not
banded); else measure more. Recency: value ≥ 3 pp with lower bound > 0 → a windowed prior; else a
static list serves as well (the action says which). {#m5-q1-bands}

#### Q2: blend beside scan-prompt {#m5-q2}

Primary blend, at the query's own budget: with n = the items `scan_prompt` delivered, keep its
top n − ⌈n/4⌉ by rank and add the prior's top ⌈n/4⌉ keys not already among them. Secondary: the
8-slot form (its top 6 + the prior's top 2). Metric: Δ = reach(blend) − reach(scan-prompt's n
items alone) on all new-touch golds, paired bootstrap over units. Cost: payload bytes (each prior
item costs the median `bytes` of delivered code/doc item lines; dropped items give back their own
`bytes`), and false reach (the share of the list's keyed items not touched in the window).
Bands (only if Q1 passes): fewer than 30 held-out units → measure more; Δ ≥ 5 pp, lower bound ≥ 2
pp, false reach no worse than scan-prompt alone + 5 pp, payload change ≤ +25% → **build** the
blend; Δ < 2 pp or upper bound < 3 pp → **drop**; else measure more. {#m5-q2-bands}

#### Q3: stability and already held {#m5-q3}

Day-to-day: Jaccard of `P_W*` top-10 at each held-out day's 00:00 UTC with the previous day's.
Already held: per held-out unit, the share of `P_W*`'s top ⌈n/4⌉ the session had already touched
(any thread) before the query; also the share delivered earlier in the session by any channel.
Bands on the mean already-held share (touched or delivered): ≥ 50% → the prior must be deduped
against the session before delivery; 15-50% → dedupe re-deliveries only; < 15% → no dedupe. {#m5-q3-bands}

#### Q4: who it serves {#m5-q4}

Q1 lift and Q2 Δ split by M4's three activity modes (the ring window at the query; modes re-fitted
by `cand8_activity_mode.py`'s exact procedure on the new copies, centroids reported to compare with
M4's) and by the gold's kind (code, doc, ruling, bug row, memory). A stratum is **served** when its
lift's lower bound > 0 and **not served** when its upper bound < 3 pp; else undetermined. If Q2
builds and only some modes are served, the action gates the prior to those modes. {#m5-q4-bands}

Volume: held-out-style units a week over 2026-11-11 → 11-25. {#m5-volume}

### Results {#m5-results}

Script `m5_popularity_prior.py`, run 2026-11-25 on fresh copies (deleted after); output in
`run-output-m5-2026-11-25.txt`. Pre-registration `f96cebc5`. 809 `scan_prompt` units, 10,285
new-touch events. One prior item costs 55 bytes (median train code/doc item line). The held-out
units come from 4 sessions, so no session-cluster interval. {#m5-results-note}

| Q | metric (held-out) | result, 95% interval | band | action |
|---|---|---|---|---|
| 1 | reach@10 of golds scan-prompt missed, n = 126 | `P_7` (W* = 7 on train) 0.135 [0.086, 0.205] vs chance 0.016: **lift +11.9 pp [+5.6, +18.3]**; recency value vs time placebo **+0.8 pp [−3.2, +4.8]**; vs M4's fixed list −0.8 pp [−7.9, +6.3] | pass | go to Q2; a static list serves as well as a windowed one |
| 2 | reach of all new-touch golds, blend at 25% of scan-prompt's own budget vs scan-prompt alone, n = 130 | 0.138 vs 0.085: **Δ +5.4 pp [+1.5, +10.0]**; false reach 0.957 vs 0.974; payload −3.5% (median) | measure more (lower bound 1.5 < 2 pp) | do not build yet; re-measure on more held-out sessions |
| 3 | mean share of the prior's added items the session already held | touched or delivered **0.926 [0.894, 0.955]** (touched 0.913, delivered earlier 0.497); top-10 day-to-day Jaccard 0.814 (min 0.429) | ≥ 50%: dedupe required | any build dedupes against the session |
| 4 | Q1 lift and Q2 Δ by mode and gold kind | served: the non-tool-heavy mode (Q1 +15.7 pp [+4.3, +25.7], n 70; Q2 +11.1 pp [+4.2, +18.1], n 72) and code golds (Q1 +19.7 pp [+9.9, +31.0], n 71). Not served: doc golds (0 of 62) and memory golds (0 of 11); in Q2 the read/search mode (+0.0 [+0.0, +0.0]) and the bash-heavy mode (−3.1 [−9.4, +0.0]) | — | if built, gate to the non-tool-heavy mode and to code items |

{#m5-table}

- **Q1 by W** (held-out reach@10): 3 days 0.103, 7 days 0.135, 14 days 0.151; @20 0.175 / 0.230 /
  0.222. False reach@10 0.938.
- **Q2 8-slot form** (top 6 + prior 2 vs top 8): 0.077 vs 0.054, Δ +2.3 pp [+0.0, +5.4].
- **Dedupe, post hoc** (not pre-registered; added once Q3 read ≥ 50%): the own-budget blend with
  the prior's items deduped against the session also reaches 18 of 130; 4 units are lost and 4
  gained, so the dedupe Q3 requires costs nothing in reach here.
- **Modes** were re-fitted by candidate 8's procedure on the new copies: k = 3, silhouette 0.267,
  the same three centroids as M4 within 0.02 per share, with the labels permuted (here mode 0
  read/search, mode 1 bash-heavy, mode 2 non-tool-heavy). Q1 in the read/search (n 30) and
  bash-heavy (n 26) modes: +6.7 and +7.7 pp, lower bounds 0.0: undetermined. Rulings and bug rows:
  2 units each, not read.
- **Volume:** 109.5 `scan_prompt` units with a missed new-touch gold a week.

{#m5-results-list}

**Not measured:** a second project ("per project" is refmatrix only); use (golds are touches,
proximity); bytes of what the prior would really render (one item line is assumed per item);
session-clustered intervals (4 held-out sessions). The time placebo and the fixed list tie the
windowed prior, so what the prior captures is which files are touched across sessions, not what
changed in the last days; the hub files behind it were not broken out. {#m5-not-measured}

## M6: retrieval pressure {#m6}

Brief [[agent-brief-m6-retrieval-pressure]] (Q91 = a, L257). Should an item retrieval keeps
returning, turn after turn, carry a running per-session score, for prediction, for the order of
10.2's held line, or for a tier upgrade? Measured before it shapes
[[task-10.2-plan-10-injection-dedup]].

rel: implements -> [[agent-brief-m6-retrieval-pressure]]
rel: related-to -> [[task-10.2-plan-10-injection-dedup]]

### Pre-registration {#m6-prereg}

Written before any M6 result was computed; committed alone. Known before writing: M4 and M5's
results, the record shapes, and that `recall-events.jsonl` logs no tier: `body_bytes` is null, and
a delivered row's `bytes` is bimodal on `prompt_recall` (< 125 B, the hook line, against 125-1,000
B with a body) but not on `scan_prompt` (every row 0-150 B). {#m6-prereg-note}

- **Data.** Fresh `cp -c` copies of `recall-events.jsonl`, the STM rings, the transcripts with
  `subagents/`, the memory dir; deleted after the run.
- **Joins and split.** M4's `m4_common.py` and `build_units` unchanged; T* fixed at M4's C1 value
  (2026-11-15 03:13:18 UTC), as in M5. Touch, window (10 calls, ending at the next prompt) and
  new-touch gold as [[#defs]]; a touch also counts `rmx memory get <name>` as a touch of
  `memory/<name>` (the pointer tier's fetch form).
- **Pressure.** Per session and file key, at query q: `p(q) = Σ_r w_r · d^(turn(q) − turn(r))`
  over every hook-channel (`scan_prompt`, `prompt_recall`, `session_start`, `precompact`)
  retrieval row r of the key with turn(r) < turn(q) (earlier prompts only; the current call is
  baseline iii). d ∈ {0.70, 0.85, 0.95}. Variants: *count* (w = 1, one per query), *rank*
  (w = 1/rank), *channel-split* (count over `scan_prompt` rows only, and over `prompt_recall` rows
  only). Primary: count, d = 0.85 (`RMX_STM_DECAY`'s default).
- **STM node score.** Each session's ring copy is replayed in order through `stm.Stm._apply_turn`
  (the live `record` path: `new_turn` on `input`, refs as recorded), and the item's score at the
  query time is `stm._node_score` over `stm._graph_degree`, as `focus_view` computes it (imported
  from the clone's `src/refmatrix/stm.py`, not re-implemented). A key's score is the max over the
  nodes whose name resolves to that key; 0 when none does. Ring times are local
  (America/Los_Angeles). Pins are not in the ring, so `W_PIN` contributes 0.
- **Popularity.** M5's prior: the key's new-touch count in the 7 days before q.

{#m6-prereg-defs}

#### Q1: prediction {#m6-q1}

Candidates: every keyed item retrieved by a held-out hook query unit; label = the key is a
new-touch gold of the unit's window. Scores: (i) STM node score, (ii) popularity, (iii) −rank in
the current call, (iv) pressure. Combinations are logistic regressions (scikit-learn, standardised
features, default L2) fitted on train candidates. Metric: held-out AUC; Δ_b = AUC(b + pressure) −
AUC(b) for each baseline b, and Δ_all = AUC(i + ii + iii + pressure) − AUC(i + ii + iii);
bootstrap over query units (2,000, seed `m6`). Bands on the primary variant: fewer than 30
held-out positives → measure more; Δ_all ≥ 0.03 with lower bound > 0 and each Δ_b ≥ 0.02 with
lower bound > 0 → **build** (pressure as its own feature); Δ_all < 0.01 or its upper bound < 0.02
→ **drop**; else measure more. Other variants are reported, not banded. {#m6-q1-bands}

#### Q2: held-line ordering {#m6-q2}

Units: held-out hook query units with at least one held item (delivered by a hook query on an
earlier prompt of the session, after the session's last `precompact` row) touched in the window
(any touch: a held item is by definition already seen; the new-touch stratum is reported).
Orders over the unit's held items: 10.2's default (current rank, h16 / 10.6 p2) vs descending
pressure (ties by rank); STM-score order reported as a reference. Metric: reciprocal position of
the first held item touched in the window; Δ MRR = pressure − default, paired bootstrap over units.
Bands: fewer than 30 units → measure more; Δ MRR ≥ 0.05 with lower bound > 0 → **build** (order
the held line by pressure); Δ MRR < 0.01 or upper bound < 0.02 → **drop**; else measure more. {#m6-q2-bands}

#### Q3: tier upgrade {#m6-q3}

Tier is inferred from bytes on the channels where it is bimodal: a `prompt_recall` or
`session_start` delivered row of < 125 B is a pointer, 125-499 B an excerpt, ≥ 500 B full.
`scan_prompt` rows carry no inferable tier and are excluded. Items: keys first delivered in a
session as pointer or excerpt. An item *crosses* band b at its first query with primary pressure
≥ b, b ∈ {1.5, 2.5, 4.0}. Outcome: a touch of the key in the same session, any thread, within the
next 5 user turns after the crossing (for the base rate: after the first delivery). Precision(b) =
crossers with the outcome / crossers; base = the outcome rate after first delivery over all such
items. Cost: crossings per session × (median ≥ 500 B row − median < 125 B row). Held-out items
only (first delivery at or after T*). Bands per b: fewer than 30 crossers → measure more;
precision ≥ 2 × base with Wilson lower bound > base and ≤ 20 upgrades per session → **build**
the upgrade at the lowest such b; precision < 1.25 × base or Wilson interval includes base →
**drop** that b; else measure more. {#m6-q3-bands}

#### Q4: self-reinforcement {#m6-q4}

On the Q1 held-out candidates: Spearman ρ of primary pressure with the STM node score, and with
prompt-term overlap (the share of the item name's tokens, split on non-alphanumerics, that appear
in the current prompt's terms under `scan._PROMPT_STOPWORDS`), bootstrap intervals over query
units. Bands: ρ(STM) ≥ 0.9 → pressure **restates STM**, and Q1-Q3's actions become drop; 0.7-0.9
→ largely redundant, said beside Q1; < 0.7 → distinct. {#m6-q4-bands}

Volume: candidates, held units and crossers a week over 2026-11-11 → 11-25. {#m6-volume}

### Results {#m6-results}

Script `m6_retrieval_pressure.py`, run 2026-11-25 on fresh copies (deleted after); output in
`run-output-m6-2026-11-25.txt`. Pre-registration `2049188d`. 1,647 hook query units carry
pressure. Held-out candidates come from 667 units in 4 sessions; no session-cluster interval.
{#m6-results-note}

| Q | metric (held-out) | result, 95% interval | band | action |
|---|---|---|---|---|
| 1 | AUC gain from adding pressure (count, d 0.85) to each baseline; 12,900 candidates, **23 positives** | single AUC: pressure 0.440, STM 0.542, popularity 0.662, rank 0.811. Δ_STM −0.019 [−0.118, +0.073]; Δ_pop −0.200 [−0.342, −0.063]; Δ_rank −0.382 [−0.491, −0.264]; **Δ_all −0.191 [−0.293, −0.084]** | measure more (underpowered: 23 < 30 positives) | do not add pressure as a feature; every interval that excludes 0 is a loss |
| 2 | mean reciprocal position of the first held item touched, n = 40 units | default (rank) 0.435, pressure 0.553: **Δ +0.118 [−0.038, +0.276]**; STM-score order (reference) 0.828 | measure more | keep 10.2's rank order; STM order is the one to pre-register next |
| 3 | precision of a later touch within 5 turns after crossing band b; 570 held-out items first delivered as pointer/excerpt (5 pointers) | base 5/570 = 0.009; b 1.5: 2/166 = 0.012 [0.003, 0.043]; b 2.5: 0/69 [0, 0.053]; b 4.0: 0/23 [0, 0.143] | drop (1.5, 2.5); measure more (4.0: 23 crossers) | no tier upgrade |
| 4 | Spearman ρ of pressure with STM node score and with prompt-term overlap | ρ(STM) **0.094 [0.070, 0.121]**; ρ(overlap) 0.063 [0.013, 0.106] | distinct (< 0.7) | pressure is not STM restated; it just does not predict the touch |

{#m6-table}

- **Variants (Q1, not banded).** No variant reaches the build bar. Δ_all ranges from −0.325
  (rank-weighted, d 0.70) to +0.018 (`prompt_recall`-only, d 0.95), and single-score AUCs sit at
  0.354-0.529. Strata: `scan_prompt` 15 positives, AUC(pressure) 0.489; `prompt_recall` 8
  positives, 0.387.
- **Why Q1 is not "drop".** The pre-registered order puts underpowered first. With 23 held-out
  positives every Δ interval excludes a gain, and the bands would otherwise read drop.
- **Q2 new-touch stratum.** n 13, Δ −0.343.
- **Q3 cost.** A pointer row is a median 46 B, a full row 639 B, so one upgrade costs 593 B.
  Upgrades per session: 41.5 at b 1.5, 17.2 at 2.5, 5.8 at 4.0. 81% of held-out candidates
  already carry pressure > 0.
- **STM replay.** 612 of 12,900 held-out candidates have a node score above 0.
- **Volume.** 9,384 candidates a week.

{#m6-results-list}

**Not measured:** use (golds are touches, proximity); the true tier (not logged; byte-inferred,
and `scan_prompt` excluded); pointer-first items (5 held-out); subject-partitioned STM rings (4
files; the bare session ring was replayed); pins (not in the ring); session-clustered intervals
(4 held-out sessions). The STM-order result in Q2 was a reference, not a candidate, so it carries
no band. {#m6-not-measured}

## M10: the question behind an answer {#m10}

Brief [[agent-brief-m10-answer-cue]] (Q96 = a, L265). About a third of the user's prompts answer
the lead's questions ("q94 - yes a"); scan-prompt sees only the answer's tokens. Should the
question join the cue? Measured first.

rel: implements -> [[agent-brief-m10-answer-cue]]
rel: related-to -> [[task-10.4-non-human-prompt-gate]]

### Pre-registration {#m10-prereg}

Written before any M10 number was computed; committed alone. Known before writing: M4-M9's
results, the record shapes, the hook's scan-prompt call (`--max-tokens 2000 --timeout 5`, byte
cap from `hook_budget`'s `scan_prompt` entry, 9,000 B). {#m10-prereg-note}

- **Data.** `cp -c` copies of the dev store's `catalog.read.duckdb` and `vectors/` (the
  catalog as of the copy, the same for every arm), the STM rings, the transcripts; deleted
  after. `git show` of `workflow/plan-of-plans.md` from the dev tree's history.
- **Prompts.** Every human prompt in the transcripts' main loops (M4's loader: teammate,
  task-notification and command messages excluded). Window and gold as M4 ([[#defs]]): the next
  10 main-loop calls before the next prompt; gold = the keys newly touched there. Split: M4's
  C1 T* (2026-11-15 03:13:18 UTC); **primary = held-out prompts**, all prompts reported beside.
- **Families.** *answer*: the prompt has a `Q<n>` id (case-insensitive), or, lower-cased with
  punctuation removed, it is one of `yes`, `no`, `go`, `push`, `agree`, `a`, `b`, `c`, `d`, or
  `yes <letter>`; *ack*: at most six words and starts with `ok`, `okay`, `thanks`, `thank`,
  `good`, `great`, `nice`, `cool`, `continue`, `proceed`, `perfect`, `done`, `sounds`; *other*:
  the rest.
- **Arms** (the cue is the only difference):
  1. **prompt**: the prompt text.
  2. **prompt + Q row**: plus, for each `Q<n>` in the prompt, that row of the POP's
     `#questions` table as of the last commit before the prompt (the cells after id and date,
     markdown stripped). Prompts with no `Q<n>`, or whose row does not exist yet, get arm 1's cue.
  3. **prompt + last reply**: plus the `terse` text of the session's last ring `say` event before
     the prompt (ring times are America/Los_Angeles).
- **Retrieval.** `refmatrix.scan.scan_prompt` from the clone's `src`, on `Store(<copy>,
  read_only=True)`, with the hook's arguments (`max_tokens=2000`, `rerank_timeout=5`, `rank`
  default, `max_bytes` = the `scan_prompt` budget − 1, `trace={}`). Two changes from the live
  hook, the same in every arm: the STM composite is off (it reads the live session's focus, not
  the cue), and `RMX_RERANK=0`, so the content bundle keeps BM25 order (the hub-down path; no
  live model worker is called).
- **Metric.** reach = a gold key among the keys of `trace["delivered"]` (M4's item-key mapping);
  the denominator is prompts with at least one gold. Also: the share of calls that deliver no item
  (all prompts), and payload bytes (the returned text). Δ = reach(arm) − reach(arm 1), paired
  bootstrap over prompts (2,000, seed `m10`); Wilson intervals for rates.

{#m10-prereg-defs}

#### Bands {#m10-bands}

Per arm (2 and 3), on the held-out **answer** family:

1. Fewer than 30 answer prompts with a gold → **measure more**.
2. Δ ≥ 5 pp with lower bound > 0, no other family's Δ below −2 pp (point), and median payload
   change ≤ +25% → **build** that cue.
3. Δ < 1 pp, or upper bound < 2 pp → **drop**.
4. Otherwise → **measure more**.

Arm 2 is also reported on the answer prompts that carry a `Q<n>`, since it changes nothing on the
rest. Arm 3 changes every prompt's cue, so its ack and other rows are part of its band (the
"no family below −2 pp" clause). {#m10-bands-note}

#### Amendment (L268, 2026-11-25) {#m10-amendment}

rel: amends -> [[#m10-prereg]]
rel: derives-from -> [[plan-of-plans#rulings]] {ruling: "L268"}

The text above is the original pre-registration (`8a882824`), kept as written and now amended.
The first run was stopped at 1,507 cached calls before any result was read. The diagnosis: 438
of the 627 held-out turns from M4's loader were machine turns, and one arm-2 call on a long
relayed message ran over 15 minutes. The lead ruled (L268, POP `#rulings`): {#m10-amendment-note}

- **A1, population.** A *human prompt* is a turn from M4's loader that does not start with
  `Another Claude session sent`, `<bash-`, `[Request interrupted`, `This session is being
  continued`, or a shape `stm.is_ambient_text` accepts (`<channel`, `<task-notification`,
  `[SYSTEM NOTIFICATION`). The machine-turn count is reported by kind. The arms, metric and bands
  are unchanged and apply to human prompts.
- **A2, slow calls.** Arm 2 stays uncapped, and every call keeps its real result. Calls over 60 s
  and over 600 s are counted as their own rows, and each arm is reported both with and without
  them. (The product's `--timeout 5` bounds only the rerank, which is off in every arm here.)
- **A3, run hygiene.** One process, `nice -n 15`, launched when the 1-minute load is under 8 and
  the verify lanes are idle; a progress deadline replaces the wall-clock timeout.
- **Cached results.** Calls cached before the amendment carry no duration, so every human-prompt
  call is re-run with its duration recorded. Each re-run result is compared with its cached one
  (the arms have no time-dependent step, so a difference is a finding, not noise).

{#m10-amendment-list}

**Re-split of M4-M6 (L268, sensitivity, no new bands).** M4-M6 used the same loader, so their
prompt-keyed numbers mixed machine turns in. Machine turns are real hook deliveries, so they are
split, not dropped: M4's recall ceiling (1,572 new-touch golds, 43 retrieved, 2.7%), M5's blend Δ,
and M6's STM-score held-line ordering, each by human vs machine turn, with intervals, and
whether any L-row reading changes. {#m10-resplit}

### Results {#m10-results}

Script `m10_answer_cue.py` (amended at `d279590f`), run 2026-11-25 18:25-19:31 under A3, on
copies deleted after; output `run-output-m10-2026-11-25.txt`. 406 calls; re-run against the
pre-amendment cache, 420 of 420 identical results (the arms are deterministic). {#m10-results-note}

**Population (A1).** Of 627 held-out turns from M4's loader, 438 are machine turns: 412 relayed
cross-session messages, 14 bash echoes, 6 interrupt markers, 6 compaction summaries. Over all
1,511 turns: 1,052 machine (984 cross-session). 189 held-out human prompts remain: answer 41
(28 with a Q row found), ack 1, other 147; 82 have a gold. {#m10-population}

| arm × family (held-out human) | reach of the turn's new touches (Wilson 95%) | Δ vs arm 1 (bootstrap 95%) | payload, median change | empty calls | band | action |
|---|---|---|---|---|---|---|
| arm 1 prompt, answer | 5/18 = 0.28 [0.13, 0.51] | — | — | 16/41 | — | — |
| arm 2 + Q row, answer | 5/18 = 0.28 [0.13, 0.51] | **+0.0 pp [−22.2, +22.2]** | +14.1% | 6/41 | measure more (18 < 30 answer prompts with gold) | do not build; adds nothing on the 12 Q-id answers with gold (5 → 5) |
| arm 3 + last reply, answer | 7/18 = 0.39 [0.20, 0.61] | **+11.1 pp [+0.0, +27.8]** | +40.5% | 0/41 | measure more (underpowered) | do not build as an always-on cue |
| arm 3, other | 12/63 vs 19/63 | **−11.1 pp [−22.2, −1.6]** | +228% | 0/147 | fails the "no other family below −2 pp" clause | — |
| arm 3, all | 20/82 vs 24/82 | −4.9 pp [−14.6, +4.9] | +212% | 0/189 | — | — |
| arm 2, other / all | unchanged (arm 2 = arm 1 without a Q id) | +0.0 pp | +0% | — | — | — |

{#m10-table}

- **Reading.** Neither added cue earns a build. Arm 2 changes no reach: the Q row's text does not
  steer delivery to the files the turn opens, though it removes 10 of arm 1's 16 empty answer
  calls. Arm 3 points the right way on answers (+11.1 pp, underpowered). On other prompts it
  costs 11.1 pp at 3.3× the payload, so as specified it would fail the band even at full power.
  A cue gated to answer prompts is what the numbers leave open; it is not measured here.
- **Slow calls (A2).** Three calls ran over 60 s: arm 3 `1dcd8467ee` 907 s, arm 1 `2ab80916de`
  273 s, arm 3 `865643401e` 214 s; one was over 600 s. Without them (186 and 188 prompts),
  every reach cell is identical, and the payload medians move by under 2 pp. Arm 2's calls: median 15.7 s, max 23.6 s.
  Arm 1 median 0.7 s, arm 3 median 9.1 s.
- **Limits.** Every arm is BM25 order (`RMX_RERANK=0`, pre-registered); the catalog is today's
  copy for every prompt; 18 answer prompts with a gold. A touch is proximity, not use.

{#m10-results-list}

### The three slow calls were machine sleep {#m10-slow-calls}

The lead asked whether a 273 s arm-1 call (today's product cue) is a product problem. Measured:

- **Not the cue's size.** `2ab80916de` is 3 words, 2 candidates (an answer prompt). `1dcd8467ee`
  is 61 words, 51 candidates (arm 3). `865643401e` is 35 words, 31 candidates (arm 3).
- **Re-timed twice each on the same copy** (20:04, load about 13): 2.8 / 2.7 s, 4.4 / 4.5 s and
  3.4 / 3.6 s. The stages: `build_context` 1.3-2.0 s, `_ppr_rerank` 1.3-1.4 s (`build_adjacency`
  2.9 s of 4.7 s under cProfile), `_grep_backstop` 0.6 s, `match_concepts` up to 1.0 s.
- **The wall clock matched sleep exactly.** Call starts reconstructed from the progress log
  (launch 18:25:23) against `pmset -g log`:

| call | started | lasted | `pmset` sleep |
|---|---|---|---|
| `1dcd8467ee` | 19:02:10 | 907 s | 19:02:12 "Maintenance Sleep", 904 s |
| `2ab80916de` | 19:22:07 | 273 s | 19:22:14 "Dark Wake Thermal Emergency", 275 s |
| `865643401e` | 19:27:29 | 214 s | 19:27:34 "Maintenance Sleep", 216 s |

- **Production.** `query.log` holds 3,776 `scan-prompt` latencies (2026-06-03 → 11-25): p50
  1.9 s, p95 14.2 s, p99 21.0 s, max 29.1 s, and none over 60 s. Since 2026-11-15 (n 360): p50
  3.5 s, p95 12.3 s, max 24.8 s, 95 calls over 5 s. The 273 s is not a product latency. The
  seconds-long tail is real, but M10 did not measure why. {#m10-slow-calls-prod}

{#m10-slow-calls-list}

### Re-split of M4-M6 by turn kind (L268) {#m10-resplit-results}

Script `resplit_l268.py`, output `run-output-resplit-l268.txt`. Fresh copies (transcripts at
11:30, `recall-events.jsonl` at 18:26), so totals differ slightly from the originals. Each unit
is classed by the turn its hook query answered: human, machine (A1's shapes), pull (agent
queries), or no-prompt (a hook query with no prompt in the prior 600 s, such as `session_start`).
Of 1,907 joined units: human 1,222; machine 209 (190 cross-session); pull 194; no-prompt 282.
{#m10-resplit-note}

| number | original | all (fresh) | human turns | machine turns | other strata | L-row reading |
|---|---|---|---|---|---|---|
| M4 recall ceiling (new-touch golds the query retrieved) | 43/1,572 = 2.7% | 43/1,751 = 2.5% [1.8, 3.3] | 35/1,104 = 3.2% [2.3, 4.4] | 3/91 = 3.3% [1.1, 9.2] | pull 2/310 = 0.6%; no-prompt 3/246 = 1.2% | L255 unchanged: retrieval reaches about 3% of new touches on human turns too |
| M5 Q2 blend Δ (25% of the budget) | +5.4 pp [+1.5, +10.0], n 130 | +5.8 pp [+1.4, +10.1], n 139 | **+3.7 pp [−0.9, +8.3]**, n 108 | +5.3 pp [+0.0, +15.8], n 19 | no-prompt +25.0 pp [+0.0, +50.0], n 12 | L256 unchanged (measure more, no prior built), and weaker: on human turns the interval includes 0 |
| M6 held-line order, Δ MRR vs rank order | pressure +0.118 [−0.038, +0.276], STM 0.828, n 40 | pressure +0.132; STM +0.400 [+0.263, +0.535], n 41 | pressure **+0.035 [−0.134, +0.209]**; STM **+0.296 [+0.166, +0.436]** (0.513 → 0.809), n 30 | pressure +0.195, STM +0.575, n 5 | no-prompt: pressure +0.561, STM +0.770, n 6 | L258 unchanged: no pressure score; STM order stays the candidate, and it holds on human turns |

{#m10-resplit-table}

No L-row reading changes. Two get weaker on human turns alone. M5's blend gain is now inside 0,
since part of it came from no-prompt and machine units. M6's pressure gain is about zero, while
the STM-order reference holds. {#m10-resplit-reading}
