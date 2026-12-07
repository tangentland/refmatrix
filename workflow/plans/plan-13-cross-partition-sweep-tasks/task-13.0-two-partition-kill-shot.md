---
gmd: "0.1"
id: task-13.0-two-partition-kill-shot
title: "Task 13.0: does reaching sessions-refmatrix answer real re-asked questions the project partition misses? (the GO/STOP for plan-13)"
tags: [task, plan-13, measurement, sessions, partitions, question-set]
metadata:
  node_type: task
  status: approved
  plan: plan-13-cross-partition-sweep
  gate: GO/STOP
  revision: 2
  revised: 2026-12-06
---

# Task 13.0: the two-partition measurement {#root}

> Plan: [[plan-13-cross-partition-sweep]]. Kind: a measurement task (no `src/`).
> Gate: **GO/STOP for the plan.** GO: 13.1-13.5 are built with row 7 in 0.96.0 (L515).
> STOP: the plan closes for this one report. Runs on the M lane during row 6b (L513).
> Revision 2 (arch-130, base `02cab87f`) replaces revision 1 whole ([[#rev-2]]).

rel: part-of -> [[plan-13-cross-partition-sweep]]
rel: implements -> [[plan-13-cross-partition-sweep#rereview-2026-12-06]]
rel: amends -> [[plan-13-cross-partition-sweep#gate-0]]
rel: amends -> [[plan-13-cross-partition-sweep#question-set]]
rel: derives-from -> [[agent-brief-arch-130]]
rel: derives-from -> [[bsd-plan13-cross-partition-sweep-0cb8b1a]]
rel: derives-from -> [[bsd-plan13-r2-0cb8b1a]]
rel: depends-on -> [[feedback_measure_rmx_on_its_own_problem]]
rel: depends-on -> [[feedback_measure_the_path_users_run]]
rel: depends-on -> [[refmatrix/adr-0003-canonical-partition-layout#isolate]]
rel: depends-on -> [[cross-project-leak-audit-2026-12-06#l3]]

## Revision 2: what changed {#rev-2}

- **The MemAware re-encoding arm is gone** (no MemAware framing: rmx is measured on its own
  problem). **13.6 is dropped** (row 7 may retire scan-prompt, L423).
- **Cross-partition `rel:` pairs do not exist.** 1 of 2,428,969 `entity_links` rows crosses
  partitions, and it is L3 leak debris; session cards emit no `rel:`. The provenance pair takes
  their place: 423 curated memories name an `originSessionId` whose card exists. `helix.log`
  (1,213 concept-to-session pairs) points at where a concept was last touched, not at an
  answer, so it is not a gold source.
- **`--include-sessions` cannot reach a session card on this store** ([[#facts-reach]]), so the
  conditions are re-pointed and the bar compares the project partition's union with the session
  partition's ([[#conditions]]).
- **The session leg is no longer symbolic-only:** all 109 cards are embedded
  (`vectors/sessions-refmatrix/memory.lance`). This corrects
  [[plan-13-cross-partition-sweep#legs-session]].

### Removed: the MemAware re-encoding arm {#reencode}

Revision 1 re-ingested the MemAware corpus under production names and partitions (arms D, P1-P3)
to price the session gates on a chat benchmark. It is removed, not deferred: rmx is measured on
its own problem ([[feedback_measure_rmx_on_its_own_problem]]), and this store already has the
production topology to measure on. ADR-0003 `#benchmarks` and the partition-layout survey still
cite it; whether a benchmark's chat corpus must mirror production stays their rule, not 13.0's.
Revision 1 is in git history (`02cab87f`).

## Facts, on a copy of the read snapshot at 2026-12-06 16:15 {#facts}

- **Partitions.** `refmatrix` (id 4) holds 16,321 code, 1,909 doc, 687 memory and 175,306
  concept rows. `sessions-refmatrix` (id 68) holds 109 session cards (`session-<8hex>`, kind
  memory, mtype `session`, 135 B to 842 KB, median 46 KB), 992 card-section concepts
  (`session-<8hex>#<anchor>`), and 2,651 code + 12 doc rows that are L3's leak
  ([[cross-project-leak-audit-2026-12-06#l3]]). {#facts-partitions}
- **Reach.** `rmx context` binds one partition (`daemon.py` context op, `_ctx_part`), and its
  content leg is partition-scoped (`context.py:486-487`). Links never cross partitions. So
  `rmx context` cannot return a card with or without `--include-sessions`. On the project
  partition `_is_session_card` (`context.py:1353`, filters at `:442`, `:753`, `:916`) hides 67
  ordinary concepts whose names start `session-` (`session-recall`, `session-indexer`, …), none
  of them a card. ADR-0003 `#not-exclusion` says the partition only isolates statistics; in
  practice it also hides cards from every partition-bound surface. {#facts-reach}
- **What sessions put into the store today:** {#facts-carriers}

| carrier | where, how many | reached by |
|---|---|---|
| session card: user prompts, decisions | `sessions-refmatrix`; 109. Only 27 transcripts remain on disk, so 82 sessions survive only as cards | `rmx session recall` (symbolic); `rmx -p sessions-refmatrix context` / `memory recall` |
| save-state `savestate_<12hex>` (`session/recall-state`) | project partition; 62, 53 with a card | `rmx context` content hits; CLI `memory recall` query mode; hidden in hook modes and the MCP tool |
| STM digest `focus_summary_<12hex>` (`session/digest`) | project partition; 67, 57 with a card | as save-states |
| compaction handoff `.refmatrix/handoffs/<session>.txt` | not in the store (10 files, 0 rows) | the next context only; its content is the save-state plus the recall pack |
| curated memory written in a session | project partition; 423 name an origin session with a card | `rmx context`, `rmx memory recall` |
| `handoff.md`, `workflow/past_handoffs/` (30 docs), ledgers, registries, specs | project partition docs | `rmx context` |

- **The gates that hide session rows**, and which conditions cross each: {#facts-gates}

| gate | hides | lifted by |
|---|---|---|
| G1 partition binding (structural) | every card, from `context` and `memory recall` | `-p sessions-refmatrix`, `rmx session recall` |
| G2 `context._is_session_card` | `session-*` names in a bundle: 67 non-card concepts here | `--include-sessions` |
| G3 `session/*` exclusion (`verbs.recall_patterns`, `verbs.py:1376`) | save-states and digests, in memory recall's hook modes and the MCP tool, not the CLI query mode (`memory_cmds.py:925-945`) | `--include-session` |
| G4 `pagerank._OPERATIONAL_RE` (`pagerank.py:42`; used by `ppr.py`, `net.py:195`, `enrich.py:163`) | `session-` / `digest-` names in PPR output, the `--degree` walk; misses `savestate_`, `focus_summary_` | nothing |

  `scan._is_operational_anchor` (`scan.py:826`) and `consolidate._OPERATIONAL_RE`
  (`consolidate.py:69`) gate scan-prompt and the compile, neither of them measured here. G22
  merges G2-G4 into one predicate in 0.97.0 and demotes save-states and digests in default
  ranking ([[task-dq1-operational-content-out-of-graph#decision]]); 13.0 runs before it.
- **History to mine.** `query.log` holds 4,476 `kind=scan` prompts (2026-06-03 to 12-02; 3,577
  distinct; 2,099 cut at 200 chars; 2,883 without a session id). The cards hold the full text.
  {#facts-history}

## The question set {#question-set}

A **known-item question**: a real prompt from session S2 whose answer is stored today outside
S2's own rows. It is a re-ask when a gold predates the prompt; both kinds are kept and
labelled. The set is built, frozen and approved before any condition runs. {#qs-lead}

1. **Frame:** `query.log` scan bodies, deduplicated, with commands and prompts under 25 chars
   dropped (about 3,000 remain). A seeded shuffle; the seed is recorded. {#qs-frame}
2. **Walk** the frame in order. A prompt qualifies when it asks for, or depends on, prior project
   knowledge (a decision, ruling, finding, convention, where or why), and an answer is stored
   outside S2's own rows. Every rejected prompt gets a reason code; the yield is reported. Stop
   at 60 qualified. Under 40 is a result: STOP, "re-asks are too rare to carry a verb" (Q2). At
   most 4 questions per asking session and 2 per gold. {#qs-walk}
3. **Query text:** the prompt verbatim from S2's card (located by its `query.log` prefix),
   trimmed to the sentences that ask, never reworded, at most 500 chars (Q9). A prompt whose
   card cannot be found is dropped and counted. {#qs-text}
4. **Gold set, found from the answer side.** The miner states the answer with a quoted span,
   then greps the answer's distinctive phrase across all three layers (memory bodies, docs,
   card text). Every record that states the answer is a gold. It never runs a condition on the
   question, so no gold depends on which surface found it. A card gold names the section that
   carries the span. {#qs-gold}
5. **Layer per gold:** `durable` (curated memory, ADR, other `docs/` or `workflow/` doc),
   `carried` (save-state, digest) or `session` (card). Labels are mechanical from partition,
   mtype and name. The question's class is the set of its golds' layers; `{session}` alone means
   only the session partition holds the answer (Q1). {#qs-layers}
6. **Self-exclusion** (Q3). S2's card, save-state and digest, and every memory whose
   `originSessionId` is S2, are never golds and are removed from every condition's list before
   the cut at 20. Each mined prompt sits verbatim in its own card, so without this the session
   leg finds the question itself. A question whose only carriers are S2's rows is dropped.
   Golds written after the prompt by other sessions are admitted and flagged. {#qs-self}
7. **Freeze:** `questions.jsonl` is committed with its sha256 before any run. The harness
   refuses a file whose hash differs. The user approves it row by row (Q4). {#qs-freeze}

## Conditions {#conditions}

Each runs through the deployed CLI on the copy, `--format json` / `--json`, k = 20. Every
returned item records the partition it was read from. A partition other than the condition's
is a hard error, never a zero. {#cond-lead}

| id | command | partition | role |
|---|---|---|---|
| C1 | `rmx context <q>` | project | control |
| C2a | `rmx context <q> --include-sessions` | project | the flag as named: expected identical to C1 ([[#facts-reach]]) |
| C2b | `rmx -p sessions-refmatrix context <q> --include-sessions` | sessions | the flag where cards live; returns cards and card sections |
| C3 | `rmx session recall <q> --k 20 --json` | sessions | the shipped session surface |
| C4 | `rmx memory recall <q> --k 20` | project | memory leg; CLI query mode shows save-states and digests |
| C4g | C4 with `--exclude-mtype 'session/*'` | project | G3 as hooks and the MCP tool apply it |
| C6 | `rmx -p sessions-refmatrix memory recall <q> --k 20` | sessions | dense plus symbolic over cards |

**Unions (oracle, the sweep's ceiling).** U_proj is every project-partition condition; U_sess
is every sessions-partition condition. A union hits a question when any member has a gold in its
top 20. **Decoys:** C2b, C3 and C6 run again with a deranged question's text (seeded; no question
gets its own). A decoy hit on this question's golds measures chance and size: 20 of 109 cards is
18% of the partition, and a long card matches nearly any query (Q6). {#cond-unions}

## Scoring and the bar {#scoring}

- **Hits by identity:** an item hits when its base name (before `#`) and its partition equal a
  gold's, so a card section hits its card. hit@1, hit@20 and MRR@20 per condition use Layer A's
  definitions (`eval/memaware/retrieval_eval.py:55`), on the lists left after self-exclusion.
  {#sc-identity}
- **Pooling:** depth 10 per condition. Non-card items not already golds go to one judge agent,
  shuffled and blind to condition, with the question and the quoted answer. Golds the judge
  confirms are added and marked `pool`. The judge also re-grades the frozen golds, mixed in
  unlabelled; agreement is reported. Cards are never pool-added (a card is a whole session); this
  leans toward STOP and is reported. GO is read on frozen plus pool golds; frozen-only sits
  beside it. {#sc-pool}
- **The measure:** b = questions where U_proj misses and U_sess hits; b_decoy = the same
  with decoy U_sess. U_proj never loses a question to the union, so the paired difference is
  b/n; its interval is the Wilson 95% interval of b/n (Q7). {#sc-measure}
- **GO** iff `b - b_decoy >= ceil(0.05 n)` and the Wilson lower bound of b/n is at least 0.02.
  At n = 60: b - b_decoy >= 3 and b >= 4. GO is a screen. Gate 1 (13.5) establishes the effect
  on the same set. **STOP** otherwise, or n < 40. {#sc-bar}
- **Always reported:** per condition, per class and per kind (re-ask or later answer): hit@1,
  hit@20, MRR@20. Also b, b_decoy, both intervals, the class mix with intervals, and the yield
  and rejection codes. Plus C1 against C2a (the flag's reach), C4 against C4g (G3's cost),
  U_proj against its best member (fusion inside one partition, row 7's business even on STOP),
  and which session leg carried each b question. {#sc-report}

**Read before the run:** {#sc-meaning}

- **STOP.** Reaching sessions adds nothing the project partition misses. The negative goes to
  `docs/PERFORMANCE.md#negatives`, and the plan moves to `workflow/finished/plans/` with
  outcome STOP. The C1 = C2a identity also retires 13.4's premise: flipping the flag reaches
  no card.
- **GO, carried by `{session}` questions:** sessions hold answers the carry path (save-state,
  digest, curated memory) never captured. The report says so: row 7 may fix the carry path
  instead of, or beside, a sweep.
- **GO, carried by questions that do have a durable or carried gold:** the project legs missed a
  stored answer. The report names those golds; the cheaper fix may be project-leg ranking.
- **GO carried by C2b or C6 and not C3:** 13.1's session leg is built on the partition's
  content and dense legs, not on `session recall`.

## The run {#run}

- **Copy:** at run time, the lead copies `catalog.read.duckdb` and `vectors/` into a lane
  slot. The run never opens or writes a live store, and no `REFMATRIX_ROOT` is exported.
  It is taken after L3's cleanup (bug-586, 0.93.0); any non-card row left in
  `sessions-refmatrix` is counted and dropped from C2b's list (Q10). {#run-copy}
- **Where:** a local slot user (`rmxtest1..6`) with the copy as its store, its own daemon
  (watcher off) and hub, and learning off (`learning_enabled` gates the backstop's learn step),
  so the grep backstop stays on but writes nothing (Q8, Q11). The project tree is a worktree
  at the copy's sync sha. `rmx` is the deployed build; the report records `rmx version -v`,
  `derive_status` and the model names. {#run-where}
- **Guards:** entity counts and `derive_history` must be equal before and after the run, or
  the run is void. Freshness: newest card against newest transcript at copy time (today 14:01
  against 16:18). A condition that errors or times out is an error row and is never scored as
  empty. A condition with more than 2% error rows, or any partition mismatch, is void: it leaves
  its union and the report names it. A void C1 or C3 voids the run. `-p` binds the replica read
  (`cli/__init__.py:720`) but not the daemon route, which is why C2b and C6 carry the guard.
  {#run-guards}

## Cost {#cost}

| step | who | estimate |
|---|---|---|
| harness (3 scripts) and its tests | RED and GREEN, two ch-builders (Q5) | about 150 tool calls in all |
| mining 60 questions (walk about 300-600 prompts, answer-side search) | 2 miner agents, 30 questions each | about 150 calls each, 1-2 h |
| approving the frozen set | the user (Q4) | 30-45 min for 60 rows |
| copy and slot setup | the lead | about 3 GB, 15 min |
| runs: 60 × 7 conditions + 3 decoys | the harness on the slot | about 600 CLI calls, 20-40 min |
| pool judging (depth 10, about 25 non-card items per question) | 2-3 judge agents | about 1,500 judgments, 0.5-1 M tokens |
| report | the miner or the lead | one file |

No `src/`, no release, no lane suite.

## Files and tests {#files}

- create `eval/partition_sweep/build_questions.py` (frame, walk ledger, layer labels,
  self-exclusion, freeze), `run_conditions.py` (CLI driver, partition guard, decoys, error rows),
  `score.py` (metrics, Wilson, b and b_decoy, class breakdown), `questions.jsonl`, and
  `REPORT.md` (GMD, with the copy's version, `derive_status`, lag and seed)
- create `tests/test_partition_sweep_harness.py`. The CLI is reached through `tests/fake_rmx.py`
  on PATH, a process boundary registered in `workflow/test_mock_registry.md`.

| test | must fail when |
|---|---|
| `test_the_asking_sessions_own_rows_never_score` | self-exclusion is skipped |
| `test_an_edited_frozen_set_is_refused` | the hash check is removed |
| `test_every_item_records_its_partition_and_a_mismatch_raises` | a mismatch is scored 0 |
| `test_a_failed_condition_is_an_error_row` | an error becomes an empty list |
| `test_union_hits_iff_a_member_hits` | the union returns C1's list |
| `test_decoys_are_a_derangement_and_count_against_the_gain` | a question keeps its own text |
| `test_the_bar_reads_as_pre_registered` | GO at b=3, n=60, or at b=6, b_decoy=4 |
| `test_a_section_hits_its_card_and_no_other_partition` | identity ignores the partition |
| `test_layers_come_from_partition_mtype_and_name` | a save-state is labelled durable |
| `test_scoring_matches_layer_a` | hit@k or MRR differ from `retrieval_eval.py` |
| `test_freshness_lag_from_newest_card_and_transcript` | the lag uses the oldest |

## Questions {#questions}

**Answered 2026-12-06 (L520, the user on Q245: "Approve all (Recommended)"):** Q1-Q11 each take (a), and
ADR-0003 `#not-exclusion` is amended. {#questions-answered}

Recommendation first in each.

1. **What may be a gold?** (a) any stored record that states the answer, labelled by layer. (b)
   memories and ADRs only, as the re-review wrote. (c) (b) plus cards as secondary golds.
   Decisions here live mostly in ledger rows and specs, and there are 8 ADRs. (b) also drops the
   one class only the session partition can answer, which leans the result toward STOP.
   {#q1}
2. **Composition?** (a) the natural mix from the seeded walk, measured and reported, never
   tuned; under 40 qualified is a STOP. (b) revision 1's 50/50 quota (±10%). (c) a stratified
   sample reweighted to the natural mix. A quota sets the session share by fiat, and that share
   decides GO. {#q2}
3. **Self-exclusion and time order?** (a) as [[#qs-self]]: S2's rows are never golds and are
   removed before the cut; later golds from other sessions are admitted and flagged. (b) also
   require every gold to predate the prompt. (c) none. {#q3}
4. **Who approves the frozen set?** (a) the user, row by row. These are the user's own prompts,
   and the set's builder must not also be its judge (r2 #b-8). (b) the lead. (c) an API judge,
   as `eval/memory_recall/` did (Haiku): a paid outside service that needs a key. Pool judging
   is one blind agent judge in every option. {#q4}
5. **Harness build:** (a) RED and GREEN, because this task's design drew 5 BULLSHIT and 12
   findings before any code existed and its guards are what make the number trustworthy. (b) one
   agent, as eval code with no product contract. {#q5}
6. **Chance control?** (a) decoys, with GO read net of them. (b) the interval alone. {#q6}
7. **The comparison and bar?** (a) as [[#sc-bar]]: U_sess's gain over U_proj, net of decoys, at
   least 0.05 with a Wilson lower bound of at least 0.02. (b) revision 1's bar: the union against
   the best single condition, at least +0.05 hit@20, interval reported. That bar credits
   fusion inside the project partition to the sessions. (c) (a) at 0.10. {#q7}
8. **Where the run executes?** (a) a local slot user with its own daemon and hub on the copy.
   (b) a mini slot (3 GB to sync). (c) in-process verbs on the copy: not the path users run,
   and `memory recall` needs a daemon for its embedder. {#q8}
9. **Query text?** (a) the prompt verbatim, trimmed to its asking sentences, 500 chars at most.
   (b) the 200-char `query.log` body. (c) an agent-written lookup phrase (adds a rewriter as a
   variable). {#q9}
10. **When is the copy taken?** (a) after L3's cleanup, with residue counted. (b) now, with
    C2b's non-card rows dropped and counted. {#q10}
11. **Grep backstop?** (a) on, with `learn.off` and a worktree, since it is the control's
    default; the report records how often it fired. (b) `--no-grep` on every context
    condition. {#q11}
