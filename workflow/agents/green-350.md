---
gmd: "0.1"
id: agent-brief-green-350
title: "Brief: green-350 (ch-builder, GREEN of 35.0): GMD 0.2's toolkit change"
tags: [agent-brief, green, 0.94.0]
metadata:
  node_type: brief
  created: 2026-12-08
---

# green-350: GREEN of 35.0 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-350, `ch-builder`. **Kind of work: GREEN of a feature's first build** (35.0, GMD
0.2): you make red-350's tests and its upstream gate cases pass, and never change them. Named
teammates get no preloaded skills (bug-642): read `.claude/skills/dispatch-red-green/SKILL.md`,
`self-audit`, `lane-verify`, `mutation-loop` and `ch-builder-local` first. {#lead}

## Where {#where}

- **Refmatrix:** clone `/Volumes/littlebig/refmatrix-green-350`, branch `green-350`: master with
  red-350 `4f848664` merged (the dispatch names the sha). `scripts/lane-mini.sh`, else
  `lane-local.sh`; never slot 7.
- **Upstream GMD:** clone `/Volumes/littlebig/gmd-green-350`, branch `green-350` at red-350's
  `f0f0cbb` (upstream `main` `a541248` plus RED's 27 gate cases). You commit the toolkit half
  there. You never write in `~/claude_tools/gmd` (L342): the lead fast-forwards it.

## Read {#read}

- The spec `workflow/plans/plan-35-lean-bookkeeping-tasks/task-35.0-gmd-0-2.md`: D1-D7, `#files`
  (the slice order A, B, C and every file), `#red-settled`, `#mutants`, `#risks` 4 and 10.
- red-350's notes `workflow/implementation_summaries/red-350.md`: `#e-table` and `#spec-issues`
  (items 4-7 fix formats the spec leaves open; the tests hold them).
- red-350's brief's amendments A1-A3 (`workflow/agents/red-350.md` on master).

## The upstream-first order (spec D6, risk 4) {#upstream-order}

1. Build the toolkit half in the gmd clone (`lint.py`, `section.py`, `gmd`, `SPEC.md`,
   `PRIMER.md`), one commit per slice, A then B then C, then D7. Run
   `python3 scripts/test-lint-gates.py` there: every case passes, RED's 27 included.
2. Mirror it into the refmatrix clone (`tools/gmd/`, `docs/gmd/`; `audit.py` re-vendored from
   upstream, which it lags by the bug-179 fix), write `tools/gmd/UPSTREAM` pinned to that
   upstream sha, and commit.
3. SendMessage the lead (`team-lead`) the upstream sha and the gate tally. The lead reads the
   upstream diff, runs the gate test, fast-forwards `~/claude_tools/gmd` and runs
   `scripts/lane-gmd-sync.sh all`, then replies. **Your lane runs wait for that reply**: before
   it, a lane's upstream lacks your pin and A7 exits 2. Before it you may iterate in your clone
   with `GMD_UPSTREAM=/Volumes/littlebig/gmd-green-350`; that is not the run that counts.
4. A later upstream fix repeats steps 1-3 (the lead fast-forwards again).

## Tests {#tests}

- Every RED test passes on a lane at your committed sha: the five refmatrix files the notes'
  `#files` names. G1 stays green. Run them once; re-run only a test that is wrong, insufficient,
  broken or regressed.
- Also run, once, the existing tests that import what you change: `ingest_gmd`'s parity and
  bridge tests, `test_instruction_units.py`, `test_gmd_*.py`, and
  `RMX_DEV_PYTHON=<dev tree>/.venv-eval/bin/python ./scripts/lint-gmd.sh` (zero errors, zero
  warnings, the 24 rewritten docs included).
- Mutate per `mutation-loop` on the sites `#mutants` names, each killed by the test it names.

## Artifact {#artifact}

Branch commits in both clones; `workflow/implementation_summaries/green-350.md` (`kind: feature`):
per AC the change and its test, the tallies and log names, the upstream sha and its gate tally,
the rewrite script's counts (lines rewritten, merged, left), the mutation table, self-audit.
Report by SendMessage.

## Hard rules {#hard-rules}

- Read-only against every live store. `check-attr-rebuild.py` and `check-gmd-parity.py` run on
  test stores and fixtures only, never on the dev tree's `.refmatrix/`.
- No filesystem search from `/`; never export `REFMATRIX_ROOT`; never edit a RED test or a RED
  gate case; `store.py`, `daemon.py`, `verbs.py`, `cli/` and the hooks are not changed (`#files`).
- Token-conservative: scripts do the work, tallies on screen, full logs to files, targeted reads,
  memory recall at `--k 5`, no subagents, the report written once. Poll anything you run in the
  background inside your turn (bug-487).
- **Orient first:** a recall on GMD attributes, sections and the vendored toolkit (`--k 5`); a
  registry search on Families `graph-consistency` and `generated-config`; name what you found.
- **Ask (L562)** where the spec is silent or wrong, with the options and your pick; go on with
  what the answer does not change. **Time box:** as the limits say. Near a limit, ask the lead
  with the shas done, what is left, the amount and why (L558).

limits: tool_calls=700 commits=25 lane_runs=5 active_min=360

The limits exceed green-331's on purpose: three slices plus D7, 71 RED tests and 27 gate cases,
the mutant list, a 24-doc rewrite, and a wait for the lead's fast-forward (feedback: limits yield
to correctness).

## Amendments {#amendments}
- **A1 (2026-12-08, the lead, before green-350's first lane run):** the 61 mutants of `#mutants`
  run as queues, as green-331's A1: each a scratch commit on your final sha (refs
  `g350-mut-<n>`), its killing test's file on its own ref, one background command per slice's
  batch, polled inside your turn, a log per mutant. A toolkit mutant whose killer is an upstream
  gate case runs `scripts/test-lint-gates.py` in the gmd clone (no lane). None is thinned.

limits: tool_calls=800 commits=25 lane_runs=12 active_min=420
- **A2 (2026-12-08, the lead, on green-350's A14 pick and upstream fix `0b8b0dc`):** D6 steps
  2-3 done again (gates 76 pass; 0.1 lint output byte-identical to the live toolkit; upstream
  fast-forwarded; all 10 lane slots at `0b8b0dc`). A14: the pick stands, and the lead writes it
  into 35.0 D2c at the merge: the default scope is the tracked files plus the store's GMD doc
  entities by path (which also closes red-350's spec issue 1: `ingest-gmd`'s untracked files),
  and a file with no tracked row is stale against the newest `updated_at` of its entities. One
  addition: a store entity whose file is gone is reported, named and counted, never skipped;
  say in the summary which case covers it.
- **A3 (2026-12-08, the lead, on mutant 7):** as built (anchor drops narrowed to the span),
  mutant 7 is ruled equivalent: an anchor past the span vanishes only through parse state that
  crosses the span's end, and the only such state that touches anchors is the fence, which the
  fence gate refuses first. The spec's wording ("the graph diff covers the span only") covers
  edges too, and that half is not equivalent: `parse_doc`'s owner walk does not reset at an
  unanchored heading, so a `rel:` under an unanchored heading after the span takes its owner
  from the span. The lead's probe at `43b76c75`: a 0.2 doc `# T {#root}`, `## A {#a}`, text,
  `## Plain heading`, `rel: depends-on -> [[#root]]`; `gmd section set t.md#a` with content
  that adds `### New {#new}` at the span's end is refused ("edge #a rel: depends-on ->
  [[#root]]" dropped). A span-only edge diff passes it. Do: (1) your own test, not RED's B3, in
  `tests/test_gmd_attributes_sections_views.py`: that replace is refused naming the edge, the
  file unchanged, and applies once `--drop-edge` names it; (2) mutant 7b as the wording reads:
  rels dropped and added narrowed to edges whose line lies in the span (B0's extent for d0,
  B1's for d1), anchors as mutant 7; (3) run your test at your committed sha and 7b against
  it (killed); (4) the summary's mutant table: 7 equivalent as built, 7b and its killer. The
  limits line above stands (4 lane starts left; this needs at most 2).
- **A4 (2026-12-08, the lead): 35.0's fix round on bsd-350** (NO-GO until B1; report
  `bsd-350-500ac0ef.md`, `3a9bc36e` on branch `bsd-350` in `/Volumes/littlebig/refmatrix-bsd-350`).
  **B1 (BULLSHIT) is RED and GREEN in separate hands:** red-350 writes the tests on `red-350b`
  (every `report()` counter carried on `rmx sync`, `rmx ingest` and `as_dict()`); start B1 only
  from red-350's committed sha, which the lead sends you; merge `red-350b`, never change its
  tests, and fix the class (every counter on both routes and in `as_dict`), not
  `commit_unresolved` alone. **Start now, in files you already changed (L599 (2)), each with
  your own test (L448: a ch-bsd changeset review of your tests follows):**
  1. **bug-673 (S1's code half), the lead's ruling:** the graph diff computes each edge's owner
     the way the store does (an anchored heading's id; for an unanchored heading the store's
     auto id, numbered as `parse_gmd` numbers it), which is what spec D4 already claims ("that
     is the store's owner"); the store's rule is not changed (G1 holds: 8 real edges in 2 docs
     would move). Then re-judge your A3 test under that rule: if the A3 replace moves no stored
     owner, it applies unnamed and you change your own test to say so (it is yours, not RED's);
     add bsd-350's probe as a case (an unanchored `### Sub` added above a `rel:` moves its
     stored owner: refused naming the edge); extend `check-gmd-parity.py` to compare owners,
     with a planted owner drift that fails it.
  2. **bug-674 (S2):** `check-attr-rebuild.py` keys on the partition too; run it on a copy of
     the dev store's read snapshot (read-only, `.venv-eval`) and put the result in the summary
     (the spec's live check, which SA-8 left unhanded).
  3. **bug-675 (S3):** `_is_gmd` counts and says a file the bridge refuses.
  4. **bug-676 (M1, M2):** `_write_candidate` refuses by name on `OSError` and loops on
     `os.write`'s count.
  The spec's D4 text (S1's text half) and D2c's A14 scope are the lead's, at the merge. Run
  your tests once at your committed sha with RED's B1 tests when B1 lands; update the summary
  (`#fix-round`). The limits line stands.
- **A5 (2026-12-08, the lead): bug-673 is now 350-B2, BULLSHIT** (bsd-350's `#correction`: an
  independent recurrence of bug-036's mechanism; master `936dcb27`), so it holds the merge with
  B1 and takes RED from red-350 (A2 on `red-350b`: section-set cases where the stored owner
  moves). Keep the work you have built under A4 item 1 (the graph diff's store owner, the
  twin parity check, its planted drift through the test-only `--lint` option); your own tests
  stay where they are not RED's cases. Merge `red-350b` when the lead sends its sha, make
  RED's B1 and B2 tests pass, never change them, and run them with yours once at your
  committed sha.
- **A6 (2026-12-08, the lead): GREEN of 350-B1's round 3.** bsd-350's pass 2
  (`bsd-350-500ac0ef#pass-2`, master `3c637dca`) keeps 350-B1 open on the background flushes
  and the daemon legs. RED is red-350c at `0b99edd0` (clone `/Volumes/littlebig/refmatrix-red-350`,
  cut from your `5884dc12`; tests `6b823fad` + the lead's `anchors_removed_names` exemption on
  the background route; E table `red-350c.md#e-table`; `src/` untouched). Merge it and make its
  tests pass without editing them. **Ruling (the lead), the surface:** `_sync_paths` appends
  each nonzero counter of the pass's report to the sync.log line both flushes share, as
  ` <name>=<n>` tokens; no new log. Fix the class, not the site: every route that runs the GMD
  pass and writes no report (the daemon watch flush, the edit hook's async flush) carries it.
  **Run** red-350c's tests and your touched files' tests on a lane at your committed sha (the
  census file and `tests/test_gmd_edit_keeps_anchors.py` at least); a `#round-3` section in
  your summary with the sha and the tallies; send the lead your sha. bsd-350 then re-runs its
  kill and survivor bundles plus a D2-only mutant. `lane_runs` keeps one spare for the
  deployed bug-488.

limits: tool_calls=800 commits=25 lane_runs=13 active_min=420
- **A7 (2026-12-08, the lead): seen-failing lines for three of your fix-round tests.** 35.0
  merged to master (`98cc2bc7`, amend pending): its seen-failing check needs an E line for
  every test the merge adds, and three of yours have none on record:
  `test_a_rebuild_compares_each_partition_on_its_own` (bug-674),
  `test_a_rebuild_names_a_file_the_bridge_refuses` (bug-675),
  `test_a_candidate_write_is_whole_or_a_named_refusal` (bug-676), all in
  `tests/test_gmd_attributes_sections_views.py`. On a scratch branch from `ecc42e18`, put back
  each fix's src (the pre-`8c50e365` code of those three behaviours only, as named mutants), run
  the three tests once on a lane, and send the lead each one's first E line, verbatim, with the
  scratch sha. No commit on `green-350` beyond this amendment; the lead puts the lines in the
  merge message.

limits: tool_calls=800 commits=25 lane_runs=14 active_min=420
- **A8 (2026-12-08, the lead; L370: the sync and ingest CLI is yours this release, from 35.0's
  counters).** Fix group G1, one bug fix, one agent, no red run (the registry symptom is the
  evidence); summary `workflow/implementation_summaries/fix-g1.md` declaring `kind: bug fix`.
  Work on a new branch **`fix-g1`** in your clone, from master (this amendment's commit).
  **bug-096** (a memory step failed, exit 0: a silent failure on a memory path): `rmx reingest`
  prints `reingest done — 4/6 steps ok` with ✗ lines and exits 0, so a fleet loop reads every
  store as done. Exit 1 when any step failed and name each failed step on stderr
  (`src/refmatrix/cli/__init__.py` `reingest`). Census the siblings first (SA-3): every command
  that runs steps and prints a done line (`sync`, `ingest`, `reingest`, `memory` passes); fix
  each that exits 0 on a failed step in the same change, or name why not in the summary. Test
  through the CLI with a real failing step (a held writer or a busy ingest job on a test daemon
  under a short `mkdtemp()` root; never a patched step function), in the reingest test file.
  Before the fix: `rmx-master memory search` on reingest exit codes; a registry search of the
  `exit-code` tag. One lane start at your committed sha (`LANE_GUARDS` default); tally from the
  log; write the row's Fix, Status (`fixed <sha>`) and Guard cells. Report.

limits: tool_calls=800 commits=29 lane_runs=16 active_min=480
