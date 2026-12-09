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
