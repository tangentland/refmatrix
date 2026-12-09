---
gmd: "0.1"
id: agent-brief-red-cf2
title: "Brief: red-cf2 (ch-builder, RED of CF2: generated config names only what its runtime serves)"
tags: [agent-brief, red, 0.94.0, cf2, class-fix]
metadata:
  node_type: brief
  created: 2026-12-08
---

# red-cf2: RED of CF2 {#root}

rel: implements -> [[task-cf2-generated-config-ahead-of-runtime#red]]

You are red-cf2, `ch-builder`, the **RED** of a pattern's class fix (CF2 = 0930-CF1's class fix,
L545, L547; the spec amended for 680-B1 at `a58e385b`). RED and GREEN are separate hands: you
write the tests, each seen failing at master for the reason its E column names; you write no
production code. Read `.claude/skills/dispatch-red-green/SKILL.md` and your overlay
`ch-builder-local` first. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-red-cf2`, branch `red-cf2` from master (this
  brief's commit).
- **Read:** `workflow/plans/task-cf2-generated-config-ahead-of-runtime.md` whole: D1-D5, `#builtins`,
  `#failure-schema`, `#red` (R1-R14, the older-runtime helper and its mock-registry row),
  `#amend-680b1`, `#risks`; the PATTERN file
  `workflow/bullshit/2026-12-07-pattern-generated-config-ahead-of-runtime.md`; the registry rows
  bug-492 and bug-624.
- **Rulings with this brief:**
  - The spec's answers stand (L545: `--apply` writes and says each miss; L547: bodies walked,
    fenced lines and inline spans).
  - The lead on arch-cf2a's questions: (1) case 2's refusal judges the compiling process, not
    the hook runtime, as `#builtins` "Against Q-a" says; (2) the `skew` next-step class is in
    scope; (3) a `run:` naming an rmx command or option the runtime lacks stays out of CF2 (none
    exists today).
  - Build order: your RED runs now; GREEN starts after 26.5 merges (L548, D6); 33.2's RED tests
    import nothing CF2 adds, so do not touch them.
- **The tests:** R1-R14 as the table names them, each extending the file it names (no new
  per-row file; a new file only where the spec names one). The older runtime is ONE helper, a
  fake of the deployed binary (a process boundary): add its row to
  `workflow/test_mock_registry.md`. Real states otherwise: real git repos, real hook processes,
  sandbox HOMEs under a short `mkdtemp()` root; never patch the function under test.
- **Artifact:** the tests committed; `workflow/implementation_summaries/red-cf2.md` with each
  test, its E line at your RED sha and the log name, spec issues found, notes for GREEN; a report
  by SendMessage to `team-lead`.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never export
  `REFMATRIX_ROOT`; never run a dev-venv `rmx` against a live store. Run your tests on
  `scripts/lane-mini.sh`, else `lane-local.sh` (never slot 7), at your committed sha; the lanes
  carry the repo guards by default (L608); no importer sweep, no re-run of a test already run.
  Token-conservative: tallies on screen, logs to files, targeted reads, memory recall at `--k 5`,
  no subagents. Poll anything you run in the background inside your turn (bug-487).
- **Orient first:** a memory recall on generated config ahead of runtime; a context lookup on
  `capabilities`, `run_checks`, `rules_builtin`, `compile_layers`; a registry search of the
  `generated-config` family. Name what you found in the summary.
- **Ask (L562)** where the spec is silent or disagrees with the code. Near a limit, ask the lead
  with what is done, what is left, the amount and why.

limits: tool_calls=450 commits=12 lane_runs=5 active_min=240

## Amendments {#amendments}
