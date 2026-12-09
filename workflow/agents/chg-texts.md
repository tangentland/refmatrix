---
gmd: "0.1"
id: agent-brief-chg-texts
title: "Brief: chg-texts (ch-builder, a change): the process texts of L610's overhead cuts and L612's round cap"
tags: [agent-brief, change, process, 0.94.0, l610, l612]
metadata:
  node_type: brief
  created: 2026-12-08
---

# chg-texts: L610's and L612's process texts {#root}

rel: implements -> [[overhead-cuts-2026-12-08]]

You are chg-texts, `ch-builder`. **Kind of work:** a change, one agent, no red run (L610, L612
are the user's rulings; `workflow/ledgers/rulings.md`). This takes over green-0940cf's A4 (L612:
that agent reached its round cap). Read `.claude/skills/self-audit/SKILL.md` and your overlay
first. {#lead}

- **Where:** this clone, branch `chg-texts` from master `c69dec48`. Summary
  `workflow/implementation_summaries/chg-texts.md`, `kind: change`.
- **Read:** L609-L612 in `workflow/ledgers/rulings.md`; the proposal
  `workflow/plans/overhead-cuts-2026-12-08.md` (`#cuts`, `#kept`).
- **The change:** census each rule with `rmx-master grep` before editing, and change every place
  that states it, packaged templates included (each with its version and
  `src/refmatrix/templates/VERSIONS.json` row), then regenerate what `install-hooks` renders
  (with the clone's code under a throwaway HOME; keep only real changes, not stamp churn):
  1. **Cut 1, one-agent BULLSHIT rounds:** the area owner writes the test from ch-bsd's probe and
     fixes it; RED and GREEN stay for a feature's first build and a class fix; ch-bsd's confirm
     stays for shared code. Sites include the practice stance
     (`src/refmatrix/templates/practices/tdd/stance.md`, rendered into CLAUDE.md),
     CLAUDE.md `#task-completion-workflow` and `#before-commit`, `dispatch-red-green`,
     `bsd-pass`, PROJECT_PROFILE `#agents`, `workflow/plans/process-v2.md`,
     `workflow/ORCHESTRATION.md` and the overlays.
  2. **Cut 3:** an amendment is committed once, to the brief in the agent's clone (brief skill,
     ORCHESTRATION).
  3. **Cut 4:** an agent reports once, in its final message; SendMessage only to ask or to say
     it is blocked (the ch-* overlays, any brief template).
  4. **Cut 5:** the POP changes at merges and releases only (ORCHESTRATION; the save-state
     command's step 1a if rmx renders it).
  5. **Cut 6:** a MEH stays in its ch-bsd report; a registry row only at a second sighting
     (`bsd-pass`, CLAUDE.md, process-v2).
  6. **Cut 7:** `scripts/checks/impressions-cap.sh` and its unit text: cap 80, folded once per
     release (a `release-deploy` checklist step); the ch-bsd overlay and template lines that say
     50; `tests/test_gmd_anchor_parity.py` if it pins 50.
  7. **L612:** an agent gets at most 4 rounds (dispatch plus each amendment giving new work;
     raises, corrections and rulings are no round); past that a fresh agent from the brief
     lineage. In the brief skill, ORCHESTRATION and `dispatch-red-green`.
  Cut 2 (the limits) is merged already (`850df5ac`); leave it.
- **Tests:** the tests that read these texts move with them (instruction units, hooks in sync,
  template versions, the docs). Run them once as your final run, with the guards (L609), in the
  background, watched in the turn (lane-verify 5.0.0); any earlier run `LANE_GUARDS=0`.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never
  export `REFMATRIX_ROOT`. Token-conservative: targeted reads, `rmx-master` lookups, no
  subagents. Your commit check may say `gmd-lint could not run` (bug-631): run
  `./scripts/lint-gmd.sh` yourself.
- **Orient first:** a memory recall on overhead cuts; a context lookup on `stance.md` and
  `bsd-pass`. Name what you found.
- **Ask (L562)** where a text's intent is unclear. Report once, in your final message.

limits: tool_calls=700 commits=60 lane_runs=60 active_min=420

## Amendments {#amendments}

- **A1 (the lead, 2026-12-08): L613, before your final run.** Round 2. The user ruled L613 (`2975e040` on master; merge master into `chg-texts` first): a
  feature whose spec has about 8 RED rows or fewer gets no RED agent. Its architect writes the
  tests in the same run as the spec, sees each fail on a lane for its E line, and commits spec
  and tests together; GREEN stays a separate agent and never changes them. A larger feature and a
  class fix keep a separate RED agent. The lead writes no tests. Census it with `rmx-master grep`
  like the cuts above and change every place that says who writes RED: the practice stance
  (`stance.md` and its rendered CLAUDE.md region), CLAUDE.md `#task-completion-workflow` item 2,
  `dispatch-red-green`, the brief skill's item 1, PROJECT_PROFILE `#agents` (ch-architect gains a
  small feature's RED; ch-builder's RED is for the rest), `workflow/plans/process-v2.md`,
  `workflow/ORCHESTRATION.md`, the ch-architect and ch-builder overlays and their packaged
  templates (each with its version and VERSIONS row). Then your one final run covers both rounds. {#a1}
- **Ruling (ask: contradiction; the lead, 2026-12-08).** Option (1), as a merge, not a rebase:
  merge master into `chg-texts`, keep master's L610 wording, and add only the gaps chg-texts
  listed (L612 everywhere; cut 5's POP line and the save-state template's dispatched-row check;
  cut 6's bug-registry rule; cut 7's `IMPRESSIONS.md` line 9). Keep the gate texts under their
  caps with the pointer to the `brief` skill's `#amendments`. L613 is in scope (A1). One guarded
  final run covers all of it. {#ruling-ask-1}
- **Correction (the lead, 2026-12-08).** Master `9b4bd769` holds green-0940cf's A4, the texts of
  L610's cuts 1 and 3-7. Merge it (it contains `2975e040`) instead of L613's commit alone. Where
  chg-texts' text and master's say the same rule, keep master's; keep chg-texts' only for what A4
  missed, add L612's and L613's texts on top, and name in the summary which `d1a84a5e` and
  `de415ada` edits were kept and why. {#correction-1}
- **Correction (the lead, 2026-12-08).** Merge master `826215b4` or later (G11a; chg-rounds, the
  L612 cap in the limits hook). The hook counts a round as a column-0 `- **A<n>` line below
  `## Amendments`, outside a fence; a `- **Raise`, `- **Ruling` or `- **Correction` entry is no
  round. The brief skill states that convention where it writes L612, consistent with
  `agent_limits.count_rounds`, `_rounds_reason` and `docs/INTEGRATION.md` `#agent-run-limits`;
  this brief's A1 heading becomes a `- **A1` entry and the corrections `- **Correction` entries.
  {#correction-2}
