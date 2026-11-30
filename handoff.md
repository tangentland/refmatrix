---
gmd: "0.1"
id: handoff
title: "Session Handoff for refmatrix"
tags: [handoff, session]
metadata:
  node_type: handoff
---

# Session Handoff for refmatrix {#root}

Date: 2026-11-30, saved ~14:25 PST (session 32c160d3, its third save). **The process changed:**
process v2 ([[process-v2]], L384-L392) replaces the per-change ceremony: four kinds of work,
specs only for plan features, one build agent type (`ch-builder`), ch-bsd only at a release or a
plan's completion, verification at the release, the user's go / no-go before every release.
**Merged today:** fix-guard-set (bug-417), the ladder text (row 1i), fix-handoff-check
(bug-410/412/418), 26.7 (`8982e089`), H1.c3 (`b6551c53`). **0.90.1 is cut** (`c3e00d42`); its
full suite is running. The previous handoff is archived as [[handoff-028-9080ba4d-0891-window1]].

rel: supersedes -> [[handoff-028-9080ba4d-0891-window1]]
rel: depends-on -> [[plan-of-plans#queue]]
rel: depends-on -> [[orchestration]]
rel: depends-on -> [[process-v2]]

## Active goal {#active-goal}

**`/goal finish the required work to get to the beginning of the mod work`** (set 2026-11-30T07:53Z,
this session). Restore by re-issuing `/goal finish the required work to get to the beginning of the
mod work`. {#active-goal-body}

**Scope (L355, plus today's riders):** the queue at the top of [[plan-of-plans#queue]]: 1 window 1
(installed); 2 H1.c2 and H1.c3 (both merged); 3 I1.g's GREEN, then window 2; 4 29.5 (merged);
5 row 16, the plan-24 revision (approved, L365); 6 mod start. Riders: 1b, 1c, 1d, 1e, 1i merged;
1f the feedback class map (to spec); 1g, 1h dropped (L386); 1j process v2 (in flight); R release
0.90.1. Everything else is post-mod. {#scope}

**Done when** items 1-5 are merged, released and installed, and row 16's revision is approved
(it is). {#done-when}

**How work runs now (process v2, L384-L392):**
- **Feature** (a plan's functionality): ch-architect (Opus 5.5, xhigh) writes a one-page spec with
  its RED test list; RED and GREEN are two `ch-builder` instances with opposite briefs; GREEN never
  modifies RED's tests and runs only its task's tests; merge on clean tests and the lead's read
  (`git diff --stat` on RED's test files).
- **Change / bug fix:** one `ch-builder`, a needed test seen failing first, no spec. A fix that
  needs review becomes a **bug-fix group** with its adjacent rows (one area, ~5 rows), run as a
  feature.
- **ch-bsd** only at a release and a plan's completion; pass 2 checks only pass 1's BULLSHIT fixes.
- **Release:** full suite, the release pass, the flow report (a measure, L384), then **the user's
  go / no-go** (L388) on everything found; then deploy.
- **Plans** are the lead's; ch-architect task specs and ADRs; ch-doc-writer the other docs (L391).
  Every agent definition states its effort (L390). {#how}

**Position.**
- **0.90.1 (row R):** cut `c3e00d42`; the full suite `full-0901` on rmxtest7 (runner full-0900),
  67% after 68 min (start 12:53:56; overruns its 90-min box by ~20 min, told to continue), 8 F
  marks so far (log lines 10, 32, 54: 7%, 29%, 51%). Next: compare by E line with
  `full-0900.log`, then **the go / no-go list** for the user (the suite's failures; bugs opened
  since 0.90.0: bug-436..446; bsd-h1c3's partial findings), then deploy by `release-deploy`.
  Every commit shows "handoff-ac: no builtin check" until then (bug-446, version skew).
- **Row 1j (process v2):** core texts amended on master (CLAUDE.md, ORCHESTRATION, PROJECT_PROFILE
  partly, process-v2.md). build-1j: parts 1-3 and the summary committed (head `6b7a0c39`);
  amendments 1-8 (agent models and efforts, one build agent type) next, 8 as its own commit.
  build-1j4: part 4 (fold and cut tests toward the 45-min suite; head `472e8fb4`), its final
  full run after full-0901. Part 5 (archive logs, closed reports, finished plans) is the lead's, after a link plan.
- **Row 3, I1.g:** GREEN next (a ch-builder, L392), then window 2 (installs the commit-msg hook,
  bug-441). **Row 1f:** spec it (ch-architect, Opus). {#position}

**Pending user decisions:**
1. The 0.90.1 go / no-go, once its full suite finishes (L388).
2. Q156: the packaged spec chain follows process v2 for other projects, as its own row (rec yes).
3. python3.10 on the mini for bug-436 (a system change there).
4. The PATTERN-file audit (L383): rec fold it into the next plan-completion pass, not a separate run.
5. The ladder walkthrough (L380): still wanted, now that review moved to release time?
{#pending}

**Agents at save time** (in-process teammates; a restart ends them; re-dispatch from the brief
file, whose `#amendments` holds every message sent):

| agent | type | work | clone / branch | base | expected artifact | brief |
|---|---|---|---|---|---|---|
| build-1j | ch-builder (high) | row 1j parts 1-3 + amendments 1-8 | `/Volumes/littlebig/refmatrix-1j` / `process-v2-texts` | `05688aa2` | branch commits, `workflow/implementation_summaries/process-v2-texts.md`, text report | `workflow/agents/build-1j.md` |
| build-1j4 | ch-builder (high) | row 1j part 4: test fold and cull | `/Volumes/littlebig/refmatrix-1j4` / `test-fold-cull` | `e60d46e8` | branch commits, `test-fold-cull.md`, the `full-1j4` run | `workflow/agents/build-1j4.md` |
| spec-1k | ch-architect (Opus 5.5) | row 1k: compaction gets the whole save-state (L393, L394) | `/Volumes/littlebig/refmatrix-spec-1k` / `spec-1k` | `b6f50392` | `workflow/plans/task-1k-compaction-save-state.md`, text report | `workflow/agents/spec-1k.md` |
| full-0900 | ch-runner (medium) | 0.90.1 full suite at `c3e00d42`, log `full-0901` | rmxtest7 slot | `c3e00d42` | tally and E-line comparison as text | `workflow/agents/full-0900.md` (amendment 1) |

Done and idle: spec-1g (its 1g draft `ec6dc7c3` is not merged; row 1g dropped), bsd-h1c3 (stopped by
L387; partial report `/Volumes/littlebig/refmatrix-bsd-h1c3/workflow/review-output/bsd-h1c3-partial.md`),
build-267, build-h1c3, fix-0900, fix-bsdpass-l369, bsd-0900, survey-fleet, survey-frameworks. {#agents}

## This session {#did}

- **Merged:** fix-guard-set (bug-417: lanes add marked repo guards; census of fixed-path reads),
  fix-bsd-rules (row 1i, bsd-pass 3.0.0), fix-handoff-check (bug-410/412/418 with the B3 fold),
  26.7 (MEMORY.md by the 19.3 render), H1.c3 (practice packs). 0.90.1 cut. Findings closed: 0900-r1-B3,
  0900-c-B1, eleven 26.7 rows, h1c3e-B1.
- **Process v2** (L384-L392): measured the flow (66% of commits since 11-15 process-only; 258
  rulings in 15 days; the fleet and seven outside frameworks compared); the user's direction
  recorded and the procedure rewritten; spec feedback with subjects (`#spec-feedback`).
- **Bugs:** bug-436 (mini python3.10), 437 (never-red Name), 438 (local pack skills/rules not
  copied), 439 (seen-failing reads defs in strings), 440 (merge-gate clone vs worktree), 441
  (commit-msg required before window 2), 442-445 (bsd-h1c3 partial), 446 (version-skew message).
- **Memories:** `feedback_process_v2_four_kinds`, `feedback_spec_writer_on_opus` (supersedes
  planning-on-Fable). {#did-body}

## Open {#open}

- **Not pushed:** master is ~1,300 commits ahead of `origin/main` (the user pushes).
- `MEMORY.md` is over Claude Code's load limit until row 1f's class map and the live marker land.
- The seen-failing check still flags tests named by short name in summary tables (26.7, H1.c3);
  build-1j part 2 relaxes it.
- OPEN.md: the handed-off SKETCHY rows; 0890-r1-S1 / bug-396 and 0890-r1-S4 / bug-390 before
  window 1's day 7 (2026-12-07). {#open-body}

## Resume {#resume}

1. Read the compaction handoff file if one is named; `/recall-state`; this file;
   [[plan-of-plans#queue]]; [[process-v2]].
2. `ListAgents`; for each `#agents` row not alive, check its clone and logs against its brief and
   re-dispatch from the brief file.
3. When `full-0901` ends (`/Users/rmxtest7/lane/logs/full-0901.log`): compare by E line, build the
   go / no-go list (L388), put it to the user; on go, deploy by `release-deploy`.
4. Merge build-1j (lead's read, dev-tree merge gate; bug-440 for its known false failure), then
   build-1j4. Then row 3 (I1.g GREEN) and row 1f's spec.

{#resume-body}
