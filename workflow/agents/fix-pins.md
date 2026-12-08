---
gmd: "0.1"
id: agent-brief-fix-pins
title: "Brief: fix-pins (ch-builder): two tests pin a literal that the change they guard bumps (bug-654, bug-656); verify bug-655's re-rendered copies"
tags: [agent-brief, bug-fix, tests, templates]
metadata:
  node_type: brief
  created: 2026-12-07
---

# fix-pins: tests read the value they guard {#root}

rel: implements -> [[plan-of-plans#queue]]

You are fix-pins, `ch-builder`. **Kind of work: a bug fix** (one agent, no red run; the
registry symptoms are the evidence; your summary declares `kind: bug fix`). First read
`.claude/skills/dispatch-red-green/SKILL.md` (`#efficient`), `.claude/skills/self-audit/SKILL.md`,
`.claude/skills/lane-verify/SKILL.md` and `.claude/skills/ch-builder-local/SKILL.md`. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-fix-pins`, branch `fix-pins`, base master
  `6eed8fd6` (0.93.1 as deployed, tag `rmx--v0.93.1`). `scripts/lane-mini.sh` first, else
  `scripts/lane-local.sh` (group B); never slot 7.
- **The symptoms** (full-0931 at `822fe07e`, rows in `workflow/bug_registry.md` `#new`):
  - **bug-654:** `tests/test_instruction_units.py::test_first_skills_are_units[brief]`,
    `[bsd-pass]`, `[dispatch-red-green]` fail: `_SKILL_VERSION` (line 992) pins 2.1.0, 4.0.1 and
    2.1.0, and the release bumped them to 2.3.1, 4.1.2 and 2.1.1.
  - **bug-656:** `tests/test_timing_helpers.py::test_bug228_the_generated_recall_command_carries_the_5s_budget_and_with_budget_swaps_only_it`
    fails `10.0 == 5.0` (line 138): fix-626 set `hooks.PROMPT_RECALL_TIMEOUT_S = 10` (L554).
- **Build:** fix the class, not the values. bug-654: the expected version of each first skill is
  read from `src/refmatrix/templates/VERSIONS.json`'s newest entry for that template, keeping the
  test's claim (each first skill is a unit and carries `metadata.version`, L241) and making it fail
  when a template's version and its newest VERSIONS row disagree. bug-656: assert against
  `hooks.PROMPT_RECALL_TIMEOUT_S`, and rename the test for the budget, not its value (keep the
  `--with-budget` leg). Change no `src/` file.
- **Test:** run once at your committed sha on a lane: `tests/test_instruction_units.py`,
  `tests/test_timing_helpers.py` and `tests/test_repo_hooks_in_sync.py` (the last verifies
  bug-655's copies, re-rendered at `6eed8fd6`; report its result, change nothing for it).
- **Registry:** the Fix and Guard cells of bug-654 and bug-656 (and bug-655's Fix:
  `6eed8fd6`, if the third file passes). Each Fix names your sha.
- **Artifact:** branch commits; `workflow/implementation_summaries/fix-pins.md` (`kind: bug fix`,
  the tally and log name, the self-audit answers, and whether either row could have been
  withdrawn instead, L577). Report as text and send it to the lead with SendMessage.
- **Ask (L562):** where this brief and the code disagree or are silent on a choice that changes a
  test or the scope, ask the lead by SendMessage with the options and your pick.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never
  export `REFMATRIX_ROOT`; never `rmx install-hooks --apply` in the dev tree. A lane run you start
  in the background is polled inside your turn, never left for a later wake (bug-487).
- **Orient first:** a memory recall on test pins and template versions; a context lookup on
  `_SKILL_VERSION` and `PROMPT_RECALL_TIMEOUT_S`; name what you found.
- **Time box:** 60 active minutes. Near a limit, ask the lead with the shas done, what is left,
  the amount and why (L558).

limits: tool_calls=200 commits=6 lane_runs=2 active_min=60

## Amendments {#amendments}

- **A1 (ask: scope; the brief's bug-654 site):** the census found four literal version pins (`_SKILL_VERSION`, `_UNIT_VERSION`, `PACK_VERSIONS`, `_CHECK_VERSION`) → option 3: one helper (VERSIONS.json's newest row), every site, `tests/test_instruction_checks.py` added to the run; each converted site proven able to fail once with a planted mismatch.

- **A2 (2026-12-07, the lead, on fix-pins's raise request at lane_runs 2/2):** granted for reading the plant run's log and one summary commit, no new lane run. Its runs were effective: `4a0c4eb6` passed 611 on the four files, and the plant run at `a3d1c9f6` exited 1. The lead briefed lane_runs as the runs needed, not plus one (bug-488, `feedback_runner_lane_limit_plus_one`), after A1 added a run.

limits: tool_calls=200 commits=7 lane_runs=3 active_min=75
