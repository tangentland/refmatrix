---
gmd: "0.1"
id: agent-brief-chg-guards
title: "Brief: chg-guards (ch-builder, a change): split the repo guards into code and process guards and add them to a final run by what the branch changed"
tags: [agent-brief, change, lanes, guards, 0.94.0]
metadata:
  node_type: brief
  created: 2026-12-08
---

# chg-guards: run the repo guards by what changed {#root}

You are chg-guards, `ch-builder`. **Kind of work:** a change, one agent, no red run (test
tooling and marks, no `src/` contract). The user asked for it ("add changes for the tests"); it
was green-0940cf's A5, never started, and that agent retired at its round cap (L612). You take
the lane area from its brief lineage: read `workflow/implementation_summaries/fix-719.md` (the
lanes as they are after bug-720) and L608 and L609 in `workflow/ledgers/rulings.md` first. Read
`.claude/skills/self-audit/SKILL.md` and your overlay. {#lead}

- **Where:** this clone, branch `chg-guards` from master `2db3faf3`. Summary
  `workflow/implementation_summaries/chg-guards.md`, `kind: change` on its own line.
- **The change:**
  1. **Two labels for the one `repo_guard` mark:** `guard_code` (the guard reads `src/` or
     `tests/`) and `guard_process` (it reads `workflow/`, `.claude/`, `docs/`, CLAUDE.md,
     PROJECT_PROFILE or the template texts); a guard reading both carries both. Relabel every
     guard (`scripts/repo-guards.py . HEAD <a file>` lists them). `tests/test_repo_guards.py`'s
     census fails a tree reader whose label does not cover what it reads (`scanner_nodes`), with
     a planted case each way.
  2. **Add by path overlap:** `scripts/repo-guards.py` adds a guard to a final run only when the
     branch's diff (`git merge-base master <sha>`..`<sha>`) touches a path under what the
     guard reads: a code-only diff gets the code guards it can break, a text-only diff the
     process guards. `LANE_GUARDS=all` adds every guard (nightly and release); `LANE_GUARDS=0`
     adds none (L609's earlier runs). The log's line 2 names the diff base, how many were added
     and why.
  3. **Nightly, every guard on master:** the mini's nightly (the `rmxtest3` canary,
     `MINI_LANE_SLOTS`) runs with `LANE_GUARDS=all`, so drift no diff touched shows within a
     day.
  4. **Texts follow:** lane-verify's item 2, CLAUDE.md rule 9, the conftest marker text,
     operating-rules `#lanes` (each packaged template with its version and VERSIONS row; keep
     every injected checklist under its cap).
- **Tests:** through the lane scripts and `repo-guards.py` on throwaway repos: a code-only diff
  adds only code guards, a process-only diff only process guards, `all` adds every one, `0`
  none. Extend the existing lane and guard test files; no new per-round file. Earlier runs
  `LANE_GUARDS=0`; the final run carries the guards, in the background and watched in the turn.
  Report the before/after guard count for three real recent branches (fix-719, fix-g23,
  chg-texts).
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never
  export `REFMATRIX_ROOT`. Token-conservative: targeted reads, `scripts/rmx-master` lookups,
  no subagents. Your commit check may say `gmd-lint could not run` (bug-631): run
  `./scripts/lint-gmd.sh` yourself.
- **Orient first:** a memory recall on repo guards and lanes; a context lookup on
  `repo-guards.py` and `scanner_nodes`; a bug-registry search on the guards family. Name what
  you found.
- **Ask (L562)** where a choice is not yours. Report once, in your final message.

limits: tool_calls=600 active_min=360

## Amendments {#amendments}

- **Ruling (ask: label-level overlap adds every guard on real branches; the lead, 2026-12-08):**
  option (b). A guard is added when the branch's diff touches one of its read prefixes, as the
  census (`scanner_nodes`) resolves them; for each label area where the census saw none of a
  guard's reads (a subprocess or a lint it cannot see), any path in that area adds it, so the
  unseen part fails closed. The labels stay and the census checks them. Not (c): a branch's own
  summary or brief can break a guard that reads it (a GMD lint), so its own artifacts count as
  changed paths. Report the before/after counts for the three branches under (b), and name the
  2 guards with no seen read and how they are added.

- **A1 (the lead, 2026-12-08): measure guard selection by import closure; build nothing.** The
  user said yes to measuring it: the split saves little because a `src/` change adds every
  `code` guard. Measure, with a script and a short GMD doc
  `workflow/measurements/guard-import-selection-2026-12-08.md` (no `src/` or selection change):
  1. **Each guard's code reach:** the transitive closure of `refmatrix` modules its test file
     imports (through `tests/` helpers and `conftest.py`). A guard that runs `rmx`, a script or
     a subprocess of repo code reaches all of `src/` (fail closed). Report how many guards get a
     narrow closure and the median closure size.
  2. **Selection under it:** a code guard is added when the diff touches a module in its
     closure. Counts against today's selection for fix-719, fix-g23, chg-texts and the last 20
     merged branches (merge base to the merged tip).
  3. **Safety, the deciding number:** every guard failure in the guarded lane logs under
     `workflow/review-output/` (the last 30 days): would import-closure selection have added
     that guard for that run's diff? Any miss is named with why.
  4. **Time:** the guards' durations from the logs, and the minutes a typical final run saves.
  Report the numbers and a recommendation (build it, or not); the lead brings it to the user.
  Earlier runs `LANE_GUARDS=0` if any test runs at all; probably none is needed.

limits: tool_calls=500 active_min=180

- **Correction (the lead, 2026-12-08): fix the template-diff hole now, option (1).** Your
  split is already on master (`af738c29`), so the hole is live: a diff of only
  `src/refmatrix/templates/**` adds no guard that renders the templates through code
  (`test_repo_hooks_in_sync.py::test_bug170_*`, `test_this_checkouts_agents_reach_their_overlays`).
  A changed path under `src/` counts for the code area too, so every `code` guard is added, as
  for any `src/` change; one test case through `select` on a template-only diff that must add
  those guards, seen failing first. It is bug-722 (fill its Files, Fix and Guard cells; Status
  stays `open` for the lead). Your final run, guarded, then report it with A1's measurement or
  ahead of it.
