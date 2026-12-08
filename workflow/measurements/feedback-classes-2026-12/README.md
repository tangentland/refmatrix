---
gmd: "0.1"
id: feedback-classes-2026-12
title: "26.10 D6 steps 1-2: the draft feedback class map and its validation on copies"
tags: [measurement, memory-index, feedback, class-map, plan-26, read-only]
metadata:
  node_type: measurement
  created: 2026-12-04
  author: draft-2610 (ch-builder)
  base: 2f7def6b
---

# 26.10 D6 steps 1-2: the draft feedback class map {#root}

rel: evidence-for -> [[task-26.10-feedback-class-map#d6-classification]]
rel: derives-from -> [[agent-brief-draft-2610]]
rel: depends-on -> [[feedback-classes-draft-2026-12]]
rel: related-to -> [[finished-bugs#bug-535]]

Step 1 drafts D1's map; step 2 renders it on copies. Read-only: the live memory dir was copied
with `cp -Rp` into a `mkdtemp()` root under `/private/tmp/claude-501/`, the dev tree's
`.refmatrix/catalog.read.duckdb` was copied beside it, and every run had `HOME` set to a scratch
dir and `PYTHONPATH` set to this clone's `src` at `2f7def6b` (0.91.0, which carries 26.10's
reader, render and check). Ids and class names only (Q192): no hook text is committed here.
{#lead}

## Files {#files}

| file | what |
|---|---|
| `draft-map.md` | the map, ids and class names only, under its own doc id |
| `classes.py` | the same map as data, the one source `gen.py` writes from |
| `gen.py` | writes `draft-map.md`; `--memory` writes the live-ready `reference/reference_feedback_classes.md` (memory frontmatter, the same body) |
| `verify.py` | coverage (every feedback file once) and the rank rule over both edge sources |
| `measure.py`, `validate.sh` | step 2: three legs on copies, the ranking leg and a planted swap |
| `run-output-validate.txt` | `validate.sh`'s output (ids and numbers only) |

{#files-table}

## Step 1: the map {#step-1}

129 feedback memories on disk (`memory_index.collect`, kind `feedback`; every one is a
`feedback_*.md` file). 12 classes; every memory in exactly one, superseded ones too.

The edges: the files' `rel: amends|supersedes` lines and the catalog copy's `successors`
(`graph_from_store`, which reads `supersede.py`'s mapping, bug-325) agree exactly on the 60
feedback-to-feedback pairs: no pair is in one source only. 53 are in one class and every one
ranks the successor above its target (`verify.py`: `BAD 0`). 7 cross classes and carry no rank
rule (Q195):

- `lean_process_reset` (process) → `bsd_iterate_before_surfacing` (review), `planning_runs_on_fable` (agents)
- `bsd_ladder_code_by_consequence`, `bsd_r4_breaches_patterns_docs` (review) → `one_process_path_cut_queue` (process)
- `bug_fix_no_red_run` (review) → `process_v2_four_kinds` (process)
- `confirm_lite_reads_green_mutant_logs` (review) → `proportionate_process` (process)
- `deploy_tree_is_the_runtime` (deploy) → `save_state_means_handoff` (session)

12 more edges have one end outside feedback (a project or reference memory); the map does not
rank them. {#edges}

### The classes {#classes}

"Shown" is the ids on the class line at `CLASS_LINE_CHARS` 300, in rank order, the same in
both layouts (step 2).

| slug | class | n | what joins it | shown on the line |
|---|---|---|---|---|
| `process` | Kinds of work | 10 | the process path: the four kinds, RED and GREEN apart, merge on GO, the release's go / no-go and one full suite | `process_v2_four_kinds`, `red_green_separate_for_src`, `one_process_path_cut_queue` |
| `review` | Review and the lead's tests | 11 | ch-bsd's ladder and when it runs, who writes the tests of a bug fix, confirm-lites, the repo gate before a report | `bsd_ladder_code_by_consequence`, `fixer_written_tests_get_changeset_bsd`, `lead_writes_bug_fix_tests`, `bug_fix_no_red_run` |
| `ledgers` | Ledgers and the POP | 10 | L, D and Q ledgers, question ids, the POP as the source of truth and its one-line rows | `ledgers_in_own_files`, `pop_one_line_per_item`, `plan_d_labels_are_valid_ids` |
| `agents` | Dispatching and watching agents | 11 | briefs, limits, models per role, the lead's usage, idle notices, watch loops | `every_dispatch_states_its_limits`, `runner_lane_limit_plus_one`, `usage_budget_lead_context`, `spec_writer_on_opus` |
| `clones` | Clones and search scope | 9 | littlebig clones, shared trees, standing permission scopes, where a search may walk | `littlebig_permission_scope`, `isolate_work_in_littlebig_clones`, `shared_tree_no_branch_switch` |
| `deploy` | Live stores and the deploy tree | 10 | read-only live stores, the daemon as the store's door, the dev / deploy split, what may leave the machine | `subagents_read_only_on_live_stores`, `store_calls_via_daemon`, `deploy_tree_is_the_runtime` |
| `services` | Restarting daemons, hub and hooks | 10 | restart and verify after a deploy: daemon, hub, launchd, MCP, hook install, UI assets | `restart_daemon_after_promote`, `hub_restart_via_launchctl`, `launchd_install_force_leaves_it_unloaded` |
| `tests` | Tests and gates that can fail | 12 | a test or gate seen failing, the mutation loop, the verify set, lane hygiene | `red_test_must_fail_at_head`, `never_explain_away_a_failing_guard`, `clean_corpus_hides_a_dead_gate` |
| `evidence` | Evidence before claims | 15 | read an identifier or verdict, never recall it; measure the path users run before naming a mechanism | `a_verification_is_an_identifier`, `read_identifiers_at_write_time`, `causal_story_before_evidence` |
| `design` | Loud failures, reuse, one path | 10 | no silent failure, reuse existing infra and shared lists, converge repeated shapes, the main path exercises every mechanism | `errors_fail_loudly_on_the_console`, `stm_capture_is_a_memory_path`, `no_silent_failures` |
| `session` | Session state and capture | 9 | save-state and recall-state, STM capture and focus notes | `save_state_commit_adds_all`, `save_state_includes_promote`, `save_state_means_handoff` |
| `injection` | Injection and retrieval | 12 | what a hook injects and what it costs, where a rule is placed, rmx-first retrieval and grep | `rule_placement_by_injection_event`, `hook_text_is_paid_in_tokens`, `injection_presentation_rules` |

{#classes-table}

## Step 2: the render on copies {#step-2}

Three legs, each on its own copy of the memory dir: the dir as copied with no map
(`flat-nomap`), the map placed (`flat`), and the map plus a layout-1 `.memory-layout` marker
(`marked`). Flat legs write through the module entry; the marked leg writes in process with the
graph read from the catalog copy by `graph_from_store`, 26.7 AC-S1's method. `--check` and
`--check-reach` run through the module entry; `--check-reach --root` names the catalog copy.
{#method}

| what | live (as copied) | flat-nomap | flat (map) | marked (map + marker) |
|---|---|---|---|---|
| `MEMORY.md` chars (cap 24,000) | 25,221 | 25,221, `STILL OVER` | 23,088 | 23,895 |
| bytes / lines | 25,765 / 173 | 25,765 / 173 | 23,576 / 137 | 24,449 / 149 |
| feedback section chars | 19,228 (129 own lines) | 19,228 | 3,537 (12 class lines) | 3,613 (12 class lines + 1 type fold) |
| feedback lessons shown | 129 own lines | 129 | 38 of 129 | 38 of 120 with a line (9 superseded are no-line) |
| impression lessons shown | 0 (`(+5 more)` on all 10) | 0 | 24 | 24 |
| project notes folded | 189 | 189 | 108 | 14 (and 45 subject lines) |
| `- index note:` lines | none | none | none | none |
| `--check` | | exit 0, in sync | exit 0, `ranking: not checked` (flat) | exit 0, in sync, ranking checked |
| `--check-reach` | | FAILED, 0 routes, 333 judged | FAILED, 0 routes, 326 judged | **ok**: 333 judged, 50 routes, 0 missing, 30 exempt |
| a second write | | byte-identical | byte-identical | `--check` in sync |

{#numbers}

Lessons shown per class: 3 in every class but `review` and `agents`, 4 each (the shorter hooks
fit). Feedback costs at most its 12 class lines (12 × 300 = 3,600) plus the unclassified lines,
of which there are none: the class lines take 3,537 chars where the own lines took 19,228, and
the 15,691 chars freed bring 81 project notes back onto the flat index and the impression
class lines back to 24 lessons. {#per-class}

**The ranking leg ran and can fire.** The marked copy's score snapshot holds 136 `successors`;
`check_classes` over it returns `ranking: checked`, no findings. On a second copy with
`lean_process_reset` swapped above `one_process_path_cut_queue`, `--check` exits 1 and names 5
pairs (one per successor the swap put below its target), beside `STALE` (the swap changes the
rendered line). {#ranking}

**Flat `--check-reach` is not a gate.** A flat index carries no route command, so check-reach
runs none and fails at baseline too (333 unreachable with no map). With the map, the 91 rules
past their class line are reached through the map's link and recall, not a route; the marked
layout's feedback type fold (`rmx memory list --type feedback`) is what makes them reachable
there, and it does. {#flat-reach}

## Findings {#findings}

1. **`graph_from_store` on a fresh store returns an empty graph without a word.** It reads
   `store._partition_id`, which a fresh `Store(read_only=True)` leaves `None` until something
   resolves it; every memory-row query then matches nothing (0 ids, 0 subjects, empty
   `type_counts`), while `successors` stays full because `SupersedeView` reads edges unscoped
   (35,734 skipped edges against 739 when scoped). The first marked run rendered with no subject
   lines, and check-reach failed on 290 memories. Resolving `store.partition_id` first fixed the
   measurement. The daemon's paths bind the partition (`_read_with_fallback`, `with_partition`),
   so as far as I read, production is not reached; 26.7 AC-S1's method and any direct caller
   are. A small change (read `store.partition_id`, or raise on `None`) is the lead's call.
   {#f-partition}
2. **4 legacy duplicate feedback rows in the store.** `feedback-no-silent-failures`,
   `recall-state-means-resume`, `refmatrix-dev-deploy-split`, `save-state-means-handoff` sit
   beside their `feedback_*` rows (entity ids 15826-15831 against 2888076-2888079). The four
   files carry the old `name:` key and no `title`. The feedback type fold's `--limit` reads 132,
   not 129. {#f-legacy-rows}
3. **`feedback_prefer_existing_infra` is stored as `curated`.** Its frontmatter has
   `type: feedback` at top level, not under `metadata`; `collect` reads it as feedback from the
   file, the store does not. The same shape as 26.7's `reference_utilities_dir`
   ([[task-26.7-memory-index#s1-finding]]). {#f-curated}
4. **12 store edges have one end outside feedback** (for example
   `reference_idle_teammate_not_woken_by_task_notification` amends
   `feedback_check_the_log_when_an_agent_idles_on_a_background_run`). The map cannot rank them;
   recorded so a later reader does not count them as misses. {#f-foreign-edges}

## Open calls for the user (D6 step 3) {#open-calls}

1. **The 12 class names** in [[#classes-table]]: accept, rename, or merge.
2. **12 classes, not about 10.** Merging two pairs (for example `clones` into `agents`, and
   `services` into `deploy`) gives 10 and frees about 600 chars, but each merged line still
   shows about 3 rules, so 6 fewer rules are always on. The draft keeps 12.
3. **`evidence` holds 15 rules**, the largest class: split into "read it, never recall it" (6)
   and "measure first" (9) for one more line, or keep it.
4. **Rank order past the successor rule is the drafter's judgement**: within a class only the
   successor-above-target pairs are fixed; the rest is ordered by how often the rule applies.
   In `review` the successor rule puts `fixer_written_tests_get_changeset_bsd` second, above
   the rule it amends.

## L373's marker check on a copy (2026-12-04) {#marker-check}

rel: evidence-for -> [[agent-brief-draft-2610#amend-marker]]

The live dir after the map went live (L475) was copied into a scratch home's
`.claude/projects/<slug>/memory`, with `.memory-layout` placed on the copy and the store a fresh
copy of `catalog.read.duckdb`. `marker-run.sh` ran `rmx save-state --no-promote --no-sync` (this
clone's `src`, daemon down) twice for session `845fc540…`. Between the two saves it ran the index
write with the daemon's graph (`graph_from_store`, partition resolved). Output:
`run-output-marker.txt`. No launchd label was added (15 before and after). {#marker-method}

| step | files | `MEMORY.md` chars | check |
|---|---|---|---|
| as copied (flat, map live) | | 23,088 | `--check` exit 0, ranking not checked |
| marker placed | creates `.memory-layout` | 23,088 | `--check` exit 1, STALE (expected before a write) |
| save-state 1 (no daemon graph) | moves `savestate_845fc540dfba.md` into `savestates/` (rewritten there); creates `.memory_scores.json`, `.memory_index.lock` (empty); rewrites `.memory_hooks.json` (id-keyed, 26.1 AC-4) and `MEMORY.md` | 23,886 | exit 0; `--check` exit 0; one note line: no score snapshot yet |
| index write, daemon graph | rewrites `.memory_scores.json` (136 successors), `MEMORY.md` | 23,906 | `--check` exit 0 with the ranking leg checked, no findings; `--check-reach` ok: 333 judged, 50 routes, 0 missing, 30 exempt |
| save-state 2 | rewrites `savestates/savestate_845fc540dfba.md` only | 23,906 | exit 0; `--check` exit 0, in sync |

{#marker-table}

Nothing else is created, moved or removed. The other 58 top-level save-states stay where they
are until their own session saves again. The walk takes 497 memory files with no duplicate id
(59 save-states, 129 feedback). All 490 non-empty curated hooks of the flat dir read back
identical (`load_hooks`). The flat index has no hand prose to carry. The bridge's read-only dry
run (26.2 AC-3, `--path-map` onto the copy) reports `refresh_pending: 1`: `moved` 1 (not
itemised; the save-state is the only file whose path changed), `stale_before` 0, `forced` 0, `moved_legacy` 0, and 496 unchanged.
{#marker-results}

## Step 4 for the lead (D6) {#step-4}

`python3 gen.py --memory > <live memdir>/reference/reference_feedback_classes.md` after the
backup writes the map with memory frontmatter (id `reference_feedback_classes`, type
`reference`). Then `rmx save-state` and `rmx memory index <live memdir> --check`: exit 0 with
`ranking: not checked` is what the flat leg above measured. Findings 2 and 3 do not block it.
{#step-4-body}
