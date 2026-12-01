---
gmd: "0.1"
id: agent-brief-green-242a
title: "Brief: green-242a (ch-builder, GREEN, Sonnet), POP row 6: task 24.2a from red-242a's tests"
tags: [agent-brief, green, mod, plan-24]
metadata:
  node_type: brief
  created: 2026-12-01
---

# green-242a: 24.2a GREEN {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-242a, `ch-builder` in the **GREEN** role (a feature's first build, L415: RED and
GREEN in separate hands). Make red-242a's committed tests pass with concrete `src/` code. **You
write no test and change none**; a test you think is wrong goes to the lead, by message. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-242a`, branch `green-242a`: red-242a's head
  `bb48d18f` with master merged (this brief, L421). Merge master again before you report:
  fix-hooknoise (bug-473..476: `instructions.failure_report`, `stm.py` temp names, the
  agent-message skip in scan/recall, curator status) may land there meanwhile; keep its
  behaviour, and put its agent-message predicate where your verbs read the prompt.
- **Read first:** the spec `workflow/plans/plan-24-mod-transport-tasks/task-24.2a-hook-verbs-explicit-session.md`
  whole; RED's notes `workflow/implementation_summaries/task-24.2a-red-notes.md` (`#tests`,
  `#edited`, `#pins`, `#spec-issues`); the tests RED names per AC.
- **Build:** R1-R14: the `Caller` / `CALLER` resolver order and explicit `session`; the verbs
  `rmx_focus_observe`, `rmx_scan_prompt`, `rmx_sync`, `rmx_rules_fire` and `rmx_focus` action
  `summarize`, each the CLI's own body with the CLI a thin adapter (D7: the shell entries' output
  and exit codes unchanged, plan-24 `#breaks`); `@verb` fields (`writes`, `surface`,
  `idempotent_by`, `timeout`); `telemetry` `mod`, `recall_channel(trigger=)`; the R13 sites.
  Regenerate generated files with the repo's own scripts.
- **Rulings:** L421 (RED's seven spec issues and seven pins); L361, L365; L405; L415; L416.
- **Tests:** RED's tests and the tests of every file you touch, at your committed sha, on a lane
  (`LANE_GROUP=B scripts/lane-mini.sh` or `lane-local.sh`); the hook suites (`test_hook_wiring.py`,
  `test_hooks.py`, `test_instruction_dispatch.py`) must stay green (R10). Read the verdict line.
  Re-run only a test you fixed code for (L411).
- **Artifact:** branch commits; `workflow/implementation_summaries/task-24.2a-hook-verbs-explicit-session.md`
  (what changed, tests with E lines, the self-audit answers). Report as text.
- **Hard rules:** read-only against every live store (`scripts/rmx-master`, read MCP tools); no
  filesystem search from `/`; tests only on a lane at a committed sha; daemon tests under a short
  `mkdtemp()` root; never a dev-venv `rmx` against a live store; no change to
  `.claude/settings.json`.
- **Orient first:** a memory recall on "explicit session verbs caller"; context lookups on
  `verbs.resolve_session_source`, `telemetry.resolve_event_session`, `stm.Stm.record`,
  `instructions.fire`; a registry search on `memory-session` (bug-100, bug-103); name what you found.
- **Time box:** 180 active minutes; report when done or blocked.

limits: tool_calls=400 commits=30 lane_runs=12 active_min=180

## Amendments {#amendments}
