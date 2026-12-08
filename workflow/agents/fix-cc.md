---
gmd: "0.1"
id: agent-brief-fix-cc
title: "Brief: fix-cc (ch-builder): the commit-check bug group (bug-630, 631 F2/F6, 636-641), first in 0.94.0 (L560)"
tags: [agent-brief, bug-fix-group, rules-check, dispatcher]
metadata:
  node_type: brief
  created: 2026-12-07
---

# fix-cc: the commit check, correct first, then fast {#root}

rel: implements -> [[plan-of-plans#queue]]

You are fix-cc, `ch-builder`. **Kind of work: a bug-fix group** with no major finding, so one agent, no red run (L415); the registry symptoms are the evidence; your summary declares `kind: bug fix`. The user's rule (L555): fix what is wrong, duplicated or slow; drop no check and no step to fit the budget. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-fix-cc`, branch `fix-cc`, base master (the dispatch names the sha). `scripts/lane-mini.sh` first, else `scripts/lane-local.sh` (group B); never slot 7.
- **Read first:** perf-cc's report `workflow/measurements/commit-check-review-2026-12-07.md` (F1-F14, `#budget-split`, its scripts beside it, which you may reuse to measure); the registry rows below; `src/refmatrix/checks.py`, the commit-check leg in `src/refmatrix/instructions.py` (around :2330, :2498-2510, :2731-2840), `verbs.py:3397`, `verbs_host.py:66-67`, `scripts/lint-gmd.sh:113-118`.
- **The rows, in this order** (correctness first):
  1. bug-640: a budget-cut check is "not judged": name the window, the time used before the checks and each check's own time; start no check once the budget is gone and report it not started; `could not run` is not a break; a next step with the command that judges HEAD; the once marker only when every check finished; the ledger cause as budget, timeout or cannot-start, with seconds.
  2. bug-630: a merge's newly fixed row must differ from that row in every parent (perf-cc's in-memory check on five real merges is your fixture source).
  3. bug-636: one context builder for both commit paths (the merge-of-master demotion in both).
  4. bug-637: seen-failing reads an added summary once; its mutant rule reads a recorded mutant line (a mutation table or the declared form), not prose that describes one.
  5. bug-641: the commit-check leg loads the target repo's own check table, as `rmx rules check` does.
  6. bug-639: `hook_temp_roots()` once per fire, passed to each decide.
  7. bug-638: on the mod path the commit-check leg runs in a child process, off the daemon's GIL and lane; `rmx_rules_fire` declares its lane by what it writes.
  8. bug-631: F6 each check's own wall time (not wait-in-start-order); F2 the gate's three independent steps side by side. Not F1 (the upstream `lint.py` cache): it waits for 35.0's toolkit change.
- **Tests:** extend `tests/test_instruction_checks.py` and `tests/test_instruction_dispatch.py` (no per-bug file), through the entry points (`rmx rules check`, `instructions.fire` with a commit envelope) on real git repos in a short `mkdtemp()` root. Per row at least one case that fails without the fix (bug-640: a budget spent before the checks start, by a test-sized budget knob, never a real 9 s wait; bug-641: a commit in a second repo with its own table; bug-639: a counter of `hook_temp_roots` calls per fire). Measure the gate before and after with perf-cc's harness and put both in the summary. Run your tests once at your committed sha on a lane.
- **Registry:** each row's Fix and Guard cells (the lead records `fixed` at the merge).
- **Artifact:** branch commits; `workflow/implementation_summaries/fix-cc.md` (`kind: bug fix`, per row the fix and its test, the before/after timings, the tally and log name, the self-audit answers). Report as text and send it to the lead with SendMessage.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never export `REFMATRIX_ROOT`; no change to the upstream gmd toolkit; no other change.
- **Orient first:** a memory recall on rules checks and the dispatcher budget; `rmx-master context` on `run_checks` and `decide`; a registry search on Family `generated-config` and `silent-failure` for the checks; name what you found.
- **Time box:** 180 active minutes. If you expect to need more than your limits allow, ask the lead with the shas done, what is left, the amount and why (L558).

limits: tool_calls=400 commits=20 lane_runs=4 active_min=180

## Amendments {#amendments}

- **A1 (2026-12-07, the lead: re-merge before the lead's merge, L589; for a fresh builder,
  fix-cc-m, since fix-cc's session ended):** kind: change. In the clone, on `fix-cc` at
  `863fc73a`, merge master `190786bc`. Three conflicts: `.claude/rmx-instructions.json`
  (generated: regenerate it the way `863fc73a` did, never hand-merge), `tests/test_instruction_
  checks.py` (keep both sides' tests), `workflow/bug_registry.md` (keep both sides' rows and
  cells). Then run `scripts/check-generated.sh` and regenerate what it names (the mod's
  `generated/` files included), and check `templates/VERSIONS.json` keeps one newest row (bug-654's
  `released_version` reads it). Run the task's two test files once on a lane at the committed
  merge sha (`lane-mini.sh`, else `lane-local.sh`); add the tally and log name to the summary.
  Change no fix. Token-conservative: tallies on screen, full logs to files.
  `limits:` below replaces the line above for this run.

limits: tool_calls=120 commits=4 lane_runs=2 active_min=60
