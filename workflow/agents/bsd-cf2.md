---
gmd: "0.1"
id: agent-brief-bsd-cf2
title: "Brief: bsd-cf2 (ch-bsd): the shared-code pass over CF2 (0930-CF1's class fix) before it merges"
tags: [agent-brief, bsd, class-fix, cf2, 0930-cf1, 0.94.0]
metadata:
  node_type: brief
  created: 2026-12-08
---

# bsd-cf2: ch-bsd's pass over CF2 {#root}

You are bsd-cf2, `ch-bsd`. **Kind of work:** a shared-code pass at a class fix's merge (L559):
CF2 changes hooks, checks, the CLI core and `install-hooks`. CF2 is the class fix for 0930-CF1
(generated config names a capability the executing runtime lacks), which holds 0.94.0 (L382).
Read your overlay and the `bsd-pass` skill first. {#lead}

- **Where:** this clone, branch `bsd-cf2` at green-cf2's tip `e93951db`. Range: master
  `d581c7f9` (GREEN's base) to `e93951db`; RED is red-cf2 `047a7e0d`. Your report goes under
  `workflow/bullshit/` with its INDEX row and `last_run.log` line, and a record per BULLSHIT or
  GATE under `findings/`.
- **Read:** the spec `workflow/plans/task-cf2-generated-config-ahead-of-runtime.md` (with
  `#amend-680b1`), the PATTERN file
  `workflow/bullshit/2026-12-07-PATTERN-generated-config-ahead-of-runtime.md`, red-cf2's and
  green-cf2's summaries (`#risk-tests`, `#mutants`, `#spec-issues`, `#g14`, `#open`).
- **Check against:** the project's instructions (CLAUDE.md, PROJECT_PROFILE), the impressions
  and every PATTERN file, and the registry's `recurring` rows and the `generated-config`
  family's rows (bug-492, bug-448, bug-592, bug-599 among them). For each BULLSHIT, fill
  `question`, `prior`, `reach` and `class` on its record.
- **The questions that decide the merge:**
  1. Is the class closed? Every generated entry the census names (hook commands, agent tool
     lists, check units' builtins, route bodies) is judged against the runtime that executes it,
     at install, at `--check` and at SessionStart, and a miss is loud, once, with its route.
     Probe it on the real deployed 0.93.2 runtime against this tree's generated config.
  2. The four master tests GREEN changed (`#risk-tests`): three given a mod-enabled
     `CLAUDE_CONFIG_DIR` or a non-usage cause, one expecting click's refusal, and one assertion
     moved (`test_failures_allow_and_are_counted[old-rmx]`: an old rmx's `No such command` is now
     "1 call rejected as usage errors", which the lead accepted as CF2's contract, skew not
     failure). Judge whether each state change hides a real failure.
  3. The two spec mutants GREEN did not run (the compile judging the hook runtime; walking the
     packaged templates instead of the installed copies): are they covered otherwise?
  4. 680-B1's part that CF2 takes: an unknown builtin exits 127 and reads `skew`, and the compile
     refuses a unit whose builtin this rmx lacks.
- **Rate by consequence** (`bsd-pass`); a MEH stays in the report (L610 cut 6). Verdict GO or
  NO-GO for the merge, and whether 0930-CF1 closes on it.
- **Hard rules:** read-only against every live store; probes on copies or throwaway HOMEs; no
  filesystem search from `/`; never export `REFMATRIX_ROOT`; never run a dev-venv `rmx` against
  the live store. Token-conservative; no subagents.
- **Orient first:** a memory recall on generated config and runtime skew; the impressions for
  SA-6 and SA-10. Name what you found.
- **Ask (L562)** where the spec is silent. Report once, in your final message.

limits: tool_calls=500 commits=14 lane_runs=10 active_min=240

## Amendments {#amendments}

- **A1 (the lead, 2026-12-08): pass 2, the confirm of green-cf2's round, before CF2 merges.**
  Merge `green-cf2` at `32418aae` (`/Volumes/littlebig/refmatrix-green-cf2`) into this branch.
  A narrow pass (bsd-pass `#narrow`) over `e93951db..32418aae`: does cf2-B1 hold as fixed (the
  enqueue entry's call is read by `rmx_calls`; the new guard checks every rmx-managed entry and
  its planted python-wrapped case fails; your mutant `mc`, rebuilt as `801628c7`, is killed by
  R8), and does the code the fix touched hold: the new enqueue command (`J=$(cat)` read before
  the background loop, paths with spaces, the worst exit kept and counted, non-JSON input still
  counted), and bug-593 (50 `JSONDecodeError` rows in the dev store's `hook_failures.jsonl`:
  an enqueue from a backgrounded subshell read `/dev/null`) is really gone on a copy. S2's label
  and S3/S1's text: a glance. Read GREEN's runs (`green-cf2-final3` at `86cf7a20`,
  `green-cf2-final4` at `2f1bfd8d`). Verdict GO or NO-GO as `#confirm`, with its INDEX row and
  `last_run.log` line, and whether 0930-CF1 closes on the merge.

limits: tool_calls=350 commits=20 lane_runs=14 active_min=150
