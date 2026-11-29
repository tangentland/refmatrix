---
gmd: "0.1"
id: agent-brief-build-sc
title: "Brief: build-sc, POP row SC: the S0b scorer (scripts/score-injection-blocks.py and its tests), small path"
tags: [agent-brief, plan-31, task-31.5, s0b, scorer, sc]
metadata:
  node_type: brief
  created: 2026-11-29
---

# build-sc: the S0b scorer {#root}

rel: implements -> [[task-31.5-scan-prompt-block-measure#s0b]]

POP row SC (L297 (1), queued by L338). ADR 0007 `#primer` and I1.h's PRIMER reading both need
the scorer before row 14. It touches no `src/`, so this is the small path (L165): one agent
writes the tests first, sees each fail for its stated reason, then writes the script. The
script is outside `src/` but is a measurement the release relies on, so its mutation rows
stand, as L244 / Q74 = a rule for a gate script.
{#lead}

## Where {#where}

- Clone `/Volumes/littlebig/refmatrix-build-sc`, branch `task-SC-injection-scorer`, base
  `431590f9` (master). The clone is registered in `scripts/lane-groups.conf` as group B.
- Commit on that branch only. Never write in the dev tree or another clone.
- To merge master in, run `git fetch origin`, then `scripts/merge-master.sh
  /Volumes/littlebig/refmatrix-build-sc origin/master`.

{#where-body}

## Read first {#read}

- `workflow/plans/plan-31-pre-mod-loose-ends-tasks/task-31.5-scan-prompt-block-measure.md`:
  - `#s0b` whole (`#s0b-intro`, `#r0b-1` onward, `#s0b-acceptance`);
  - `#ac-1-1` and `#ac-1-2`;
  - the files table rows for the scorer and its fixtures (about `:1073`);
  - the 2026-11-26 amendments it lists.
- The capture S0 writes. That is what the scorer reads: its writer in `src/` and its record
  shape, as `#s0` names them.
- `workflow/measurements/spec-alignment-2026-11-26.md` `#rows-14-16`, and ruling L297 in
  `workflow/ledgers/rulings.md`.

{#read-body}

## Rulings you need {#rulings}

- **L297 (1):** the scorer and its tests are built now, as their own small group-B task, with no
  `src/`. The labelling, the window's reading and S2 to S3 stay row 14's: do not build them.
- **L338:** I1.i's review verb reads the scorer's **summary file** and never runs the scorer
  (I1.i Q1 = a). So the summary is a stable, documented format. Name it in the script's
  docstring and pin it in a test.
- **The no-raw-prompts rule** (`feedback_no_raw_prompts_in_public_repo`): fixtures are synthetic.
  Never commit a real transcript or a real capture; commit a hash and a redacted fixture only.
- **L337 (6):** you may log a flake or an incidental defect as bug-369 or bug-370.

{#rulings-body}

## Hard rules {#hard-rules}

- You are read-only against every live refmatrix store. These are forbidden from any shell:
  `rmx sync`, `ingest`, `ingest-gmd`, `memory add|forget`, `daemon …`, `hub …`. For lookups, use
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master <verb> …` (read verbs only). Never
  export `REFMATRIX_ROOT`.
- Never run `find /` or search from the filesystem root. If you smoke-test on the real capture,
  run read-only, on a copy, in your scratch dir, and never commit its output.
- Run tests only on a committed sha, mini first: `scripts/lane-mini.sh
  /Volumes/littlebig/refmatrix-build-sc <sha> <log-name> --timeout=900 <files…>`. Fall back to
  `scripts/lane-local.sh` (group B) only on "DID NOT RUN". Keep at most 2 runs in flight, and
  never use slot 7.
- The verify set is `tests/test_score_injection_blocks.py` plus the nine repo guards
  (`test_tmp_root_census`, `test_suite_discipline`, `test_docs_generated`,
  `test_mock_registry_coverage`, `test_deferrals_clean`, `test_wallclock_census`,
  `test_budget_outcome_census`, `test_verb_parity`, `test_bug212_r4_red`).
- Run the mutation loop as the `mutation-loop` skill says.
- Follow the test discipline in CLAUDE.md `#test-discipline`.

{#hard-rules-body}

## Orient first {#orient}

Before you write code, run these, and name what you found in the report:
- `rmx-master memory recall "discovery calls grep scored against injection"`;
- `rmx-master context` on `score-injection-blocks`, the S0 capture writer;
- a `workflow/bug_registry.md` search on `retrieval-ranking` and "capture".

{#orient-body}

## Artifact and report {#artifact}

- **Commits on the branch:**
  1. the tests and the synthetic fixtures, seen failing first (quote the E lines);
  2. the script;
  3. a short summary at `workflow/implementation_summaries/task-SC-injection-scorer.md`, with:
     - the mutants and their killing tests;
     - the verify tally;
     - the summary file's format;
     - the self-audit answers.
- **Return your report as text.** It names the head sha, the tallies, the E lines, and anything
  you could not do. Do not merge to master.
- **Box: 90 minutes.** Report when done, or SendMessage the lead (`main`) as soon as you are
  blocked.

{#artifact-body}
