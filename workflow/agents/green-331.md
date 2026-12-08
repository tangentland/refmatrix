---
gmd: "0.1"
id: agent-brief-green-331
title: "Brief: green-331 (ch-builder, GREEN of 33.1): stop no-op writes"
tags: [agent-brief, green, 0.94.0]
metadata:
  node_type: brief
  created: 2026-12-08
---

# green-331: GREEN of 33.1 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-331, `ch-builder`. **Kind of work: GREEN of a feature's first build** (33.1):
you make red-331's tests pass and never change them. Read
`.claude/skills/dispatch-red-green/SKILL.md`, `self-audit`, `lane-verify`, `mutation-loop` and
`ch-builder-local` first. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-331`, branch `green-331` (master with
  red-331 `2f4375c0` merged; the dispatch names the sha). `scripts/lane-mini.sh`, else
  `lane-local.sh`; never slot 7.
- **Read:** the spec `workflow/plans/plan-33-consolidation-and-gc-tasks/task-33.1-stop-no-op-writes.md`
  as amended (red-331 A1: the committed spool is `facts.log.txn.committed.<size>`; A2: `sync.py`'s
  `_sync_one` keeps an edited plain doc in place through ingest's bug-353 keep path, not a copy);
  red-331's notes `workflow/implementation_summaries/red-331.md` and its brief's amendments A1-A3.
- **Not yours:** R5's `apply_log_delta` case is a strict xfail on bug-247 (31.2); leave it.
- **Tests:** run red-331's four test files and any you add once on a lane at your committed sha;
  every RED case passes (the xfail stays xfailed). Mutate your `src` change per `mutation-loop`
  on the sites the spec's mutant list names.
- **Artifact:** branch commits; `workflow/implementation_summaries/green-331.md` (`kind: feature`,
  per AC the change and its test, the tally and log name, the mutation table, self-audit), the
  AC-6 measurement the spec names. Report by SendMessage.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never export
  `REFMATRIX_ROOT`; never edit a RED test; no other change. Token-conservative: tallies on screen,
  full logs to files, targeted reads.
- **Orient first:** a recall on facts.log, spools and no-op writes (`--k 5`); a registry search
  on Family `graph-consistency`; name what you found.
- **Ask (L562)** where the spec is silent. **Time box:** as the limits say (L558).

limits: tool_calls=400 commits=15 lane_runs=4 active_min=180

## Amendments {#amendments}
- **A1 (2026-12-08, the lead, on green-331's mutant-budget ask):** every mutant on the spec's list
  runs, none thinned (not (c)). (b) is out: both lane scripts count. Run them as a queue: each
  mutant a scratch commit on your final sha (git plumbing, the working tree untouched, refs
  `g331-mut-<id>`), its killing test's file run on its own ref, one after another in one
  background command you poll inside your turn, one slot at a time, a log per mutant
  (`g331-mut-<id>.log`). A survivor is re-run once on the verify set before it is reported.

limits: tool_calls=450 commits=15 lane_runs=8 active_min=240
- **A2 (AC-6 (a)'s residue, 274 events at `e470a55c`; the lead):** (c). (2) the ADR pass's
  relpath `doc` row that `purge_legacy_relpath_doc` tombstones each ingest, and (3) the two
  `stance.md` relpath rows, are no-op re-writes, 33.1's own class: fix them here (the ADR pass
  reuses the GMD doc row, and `adr_num_to_eid` names a live id), each with one case through
  `rmx ingest` added to the feature's own test file (no RED test changed), and AC-6 (a)
  re-measured. (1) the GMD id `stack-docker` held by two files (the packaged rule and its test
  fixture) is a duplicate-id data defect: write it as **bug-665** (Family `graph-consistency`,
  the M8 columns; the class fix is a duplicate id in the corpus refused or keyed by path), and
  report AC-6 (a) as 0 outside bug-665 with the event census as evidence.
- **A3 (2026-12-08, the lead): GREEN of fix round 331b** (bsd-331 HOLD, `workflow/bullshit/bsd-331-8c40228d.md`).
  Starts only on the lead's message naming red-331b's sha: merge it, never change its tests.
  (B1) one ADR lookup that ingest and sync share, by the GMD doc row (no `LIKE '%/adr/%'` or
  relpath-twin dependency); (B2) the lead's (a), on the one keep path both routes take: clear
  stale `<rel>::*` sub-rows and `<doc>#*` anchors' edges, writing nothing for unchanged ones;
  (S1) the code: append any pending `.committed` spool before a new append, so the three texts
  bsd-331 names hold (check each); (S2) AC-6 gains a sync leg (an unchanged `rmx sync` of the
  corpus and one edit through sync), re-measured; (M2) one naming rule for an `id:`-only doc on
  both routes. Mutants: one per fix site, as A1's queue. Run red-331b's tests and the touched
  files' tests once on a lane at your committed sha; update the summary. bsd-331's pass 2
  follows.

limits: tool_calls=650 commits=25 lane_runs=12 active_min=360
- **A4 (2026-12-08, the lead, red-331b done at `2984c6bc`):** start A3: merge `red-331b` from
  `/Volumes/littlebig/refmatrix-red-331`, never change its tests (notes
  `workflow/implementation_summaries/red-331b.md`). Rulings on red-331's points: (1) evidence's
  clear-and-add for an edited doc stays (33.1 D3); B2's no-write checks exclude evidence ops, as
  written. (2) S3 is a guard (passes at `8c40228d`; its power is the mutant that deletes the
  status lines). (3) B2's fix is (a) through one path: sync runs the same lenient GMD pass ingest
  runs, under `replacing_links`, so a changed anchor's edges are replaced and an unchanged one
  writes nothing; the sub-entity cleanup (B2-1) holds on both routes.
- **A5 (2026-12-08, the lead, on your M2 vs L329 (2) ask):** (b) as you picked: a markdown file
  without `gmd:` is named by its path on both routes (the lenient parse ignores `id:` without a
  `gmd:` key), which reverses A2's id-naming on the ingest route; L329 (2)'s guard stands.
  red-331 changes M2's assertion (A5 in its brief) and sends its sha; merge it then.
- **A6 (2026-12-08, the lead, on bsd-331 pass 2 `dbd31f24`: GO once P2-S1's text is fixed):**
  fold two findings, both in files this task already changes (L599 (2)). (1) **bug-669, P2-S1:**
  since `ec53cd18` a shutdown cancel no longer bounds a sync's markdown work (the batch at
  `sync.py:446` runs after a cancel; `ingest_gmd_paths` takes no cancel check; 26 plain 34 KB
  docs ran 5.28 s past the cancel). Pass the cancel into `ingest_gmd_paths`, checked per doc,
  so a cancel stops between docs and the gathered-but-unstarted docs stay queued, counted and
  said; restate `test_sync_files_cooperative_cancel`'s contract to that, and make the comment at
  `sync.py:445` true. (2) **bug-670, P2-S2:** your `purge_path` test pins only the no-log side
  of `if had:`; add the other case (a tracked file deleted and synced logs its `untrack`), so a
  never-log mutant fails. Run those two tests and the cancel test once at your committed sha
  (one lane start); then report. No further ch-bsd round (the narrowing rule): the lead reads
  the diff and merges. The limits line above stands.
