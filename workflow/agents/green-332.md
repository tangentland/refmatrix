---
gmd: "0.1"
id: agent-brief-green-332
title: "Brief: green-332 (ch-builder, GREEN of 33.2): telemetry retention"
tags: [agent-brief, green, 0.94.0]
metadata:
  node_type: brief
  created: 2026-12-08
---

# green-332: GREEN of 33.2 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-332, `ch-builder`. **Kind of work: GREEN of a feature's first build** (33.2,
telemetry retention): you make red-332's tests pass and never change them. Named teammates get
no preloaded skills (bug-642): read `.claude/skills/dispatch-red-green/SKILL.md`, `self-audit`,
`lane-verify`, `mutation-loop` and `ch-builder-local` first. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-332`, branch `green-332` at `9aca6315`
  (master with red-332 `42a08ac1` merged). **First merge master `9c4e1e4e`** (fetch it from
  `origin`): CF2 merged at `69b348ef` and changed `failure_report` and the failure-row schema
  this task builds on. Resolve conflicts for CF2's code; in a RED test file keep RED's
  assertions and ask the lead. `scripts/lane-mini.sh`, else `lane-local.sh`; never slot 7.
- **CF2's schema is settled (L545; `b7940b55`):** read CF2's spec
  `workflow/plans/task-cf2-generated-config-ahead-of-runtime.md` `#failure-schema` beside 33.2's
  `#d6-cf2`: one `failure_kind` rule, the frozen `usage_error` rollup key, `said_total` the one
  authority for "new", the clamp, the legacy keys over the live file. bsd-cf2 S1 and C-S2 (a
  rollback across CF2 and the roll-forward after it say again every row past the stored
  `dispatcher` and `capture` counts, 239 on a copy of the live log) are fixed by D6 as specced
  (ADR 0007 `#amend-15`: "the code fix is 33.2's GREEN's"). If no RED case covers that
  roll-forward, add your own test for it, seen failing first, and name it with its E line.
- **Read:** the spec `workflow/plans/plan-33-consolidation-and-gc-tasks/task-33.2-telemetry-retention.md`
  (as amended by Q289's rotation, and its `#red-settled`); red-332's notes
  `workflow/implementation_summaries/red-332.md` (`#settled`, `#tests`, `#spec-issues`); red-332's
  brief's amendments A1-A3.
- **From RED's notes, yours:** `rmx daemon status --json` is new (R2-R4, R7, R14, R16 read
  `retention` through it). R1's events-daemon case rests on the daemon's `rmx_memory get`
  emitting the `used` event from the verb host: name the classes the daemon appends to (SA-3);
  if that one is not among them, report it and never edit the case. R15's 20 ms median is tight
  on a lane: a timing failure is a report with its numbers, not a test change.
- **R17 and the hooks:** a change to the hook generator regenerates `.claude/settings.json`
  with the generator in your clone. `test_repo_hooks_in_sync` skips outside the dev tree, so
  the lead's merge gate runs it; say in the summary which entries changed.
- **Tests:** run red-332's files once on a lane at your committed sha; every RED case passes.
  Earlier runs pass `LANE_GUARDS=0`; only your final run (the sha the lead merges) carries the
  repo guards your diff touches (L609, the guard split).
- **Mutants are yours, not RED's** (RED's notes say otherwise; this brief rules): the ~30 of the
  spec's `#mutants`, on your `src/` change, run as a queue: each a scratch commit on your final
  sha (git plumbing, the working tree untouched, refs `g332-mut-<id>`), its killing test's file
  on its own ref, one after another in one background command you poll inside your turn, a log
  per mutant (`g332-mut-<id>.log`). A survivor is re-run once on the verify set before it is
  reported. None is thinned.
- **Artifact:** branch commits; `workflow/implementation_summaries/green-332.md` (`kind:
  feature`, per AC the change and its test, the tallies and log names, the mutation table,
  self-audit). Report once, in your final message (L610).
- **Hard rules:** read-only against every live store (the retention tick, rotation and
  `daemon status --json` run on test daemons under a short `mkdtemp()` root only); no filesystem
  search from `/`; never export `REFMATRIX_ROOT`; never edit a RED test; no other change.
  Token-conservative: scripts do the work, tallies on screen, full logs to files, targeted
  reads, memory recall at `--k 5`, no subagents, the report written once. Poll anything you run
  in the background inside your turn (bug-487).
- **Orient first:** a recall on telemetry ledgers, rotation and retention (`--k 5`); a registry
  search on Families `budget-latency` and `silent-failure` and on bug-333 (hook_failures.jsonl
  outside the jsonl_ledger helper, OPEN row i1b3-r1-S3); name what you found.
- **Ask (L562)** where the spec is silent or wrong, with the options and your pick; go on with
  what the answer does not change. **Time box:** as the limits say. Near a limit, ask the lead
  with the shas done, what is left, the amount and why (L558).

limits: tool_calls=500 active_min=300

The limits cover the merge, the RED run plus fixes and the mutant queues (feedback: limits yield
to correctness); commits and lane runs have no limit (L610).

## Amendments {#amendments}
- **A1 (2026-12-08, the lead): parked before any work.** 33.2's spec (header and D6) orders CF2
  first: CF2 adds `skew`, `USAGE_ERROR_RE`, `failure_kind` and `capability_said`, and 33.2's
  GREEN builds on them; CF2's GREEN waits for 26.5. The lead dispatched green-332 against that
  order and stopped it at once (no commit, clean tree at `9aca6315`). On CF2's merge the clone
  merges master and green-332 is re-dispatched from this brief unchanged.
