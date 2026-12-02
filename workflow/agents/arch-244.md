---
gmd: "0.1"
id: agent-brief-arch-244
title: "Brief: arch-244 (ch-architect, Opus): answers to red-244's spec issues for task 24.4"
tags: [agent-brief, spec, plan-24, mod]
metadata:
  node_type: brief
  created: 2026-12-02
---

# arch-244: proposed answers to 24.4's spec issues {#root}

rel: implements -> [[plan-of-plans#queue]]

You are arch-244, `ch-architect`. red-244 wrote task 24.4's RED tests and raised 12 spec issues;
several decide whether GREEN can pass. You propose one answer per issue so the lead can rule them
(as arch-242 did for 24.2, L422). You write no `src/` and no test. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-244`, branch `arch-244`, base red-244's
  notes commit `d3c59335` (the tests and notes are in it; master `d8db68a0` under it).
- **Read:** `workflow/implementation_summaries/task-24.4-red-notes.md` whole (`#spec-issues`,
  `#ts-runtime`, `#tests`); the spec
  `workflow/plans/plan-24-mod-transport-tasks/task-24.4-generated-mod-surface.md` whole; 24.5's
  spec where 24.4 defers to it (R3's modes and timeouts); ADR 0008; 24.3's summary
  `task-24.3-hub-http-discovery.md` and rulings L364, L365, L438, L439 (`workflow/ledgers/rulings.md`);
  `tests/test_modgen.py`'s docstring (the APIs RED pinned).
- **Decide, one line each, with the reason:** (1) `rules_check`'s name against d4 (rename, engine
  surface, or exempt); (2) the declared timeouts and modes AC-2 needs: a value per verb that has
  none (28), or which verbs the generator may emit without one, with 24.5 R3's numbers where
  they exist; (3) how `hub_actions` / `hub_clamped` reach the generated client (in
  `verb_schema()` or read from the registry) and the rule that `callVerb` never sends `submit` to
  the hub; (4)-(5) the prefilter and hook-args sources; (6) ratify or amend each API RED pinned
  (the `modgen` names, constants, `callVerb`'s target, the `Transport*` constructors); (7) the
  probe gaps (the `$.http.fetch` response shape, no global `Headers`, AC-3's commit order); and the
  rest of the 12. An answer that changes a spec line names it.
- **Also:** d9 says lane slots have no `claude`; red-244 ran `claude plugin validate` / `test` as
  rmxtest4. Say what the spec should say instead.
- **Artifact:** report as text: the 12 answers (plus d9), each marked *architecture* (an ADR or
  spec decision) or *detail* (wire shape, test detail), and any question that is the user's.
  No commit needed.
- **Hard rules:** read-only against every live store (`scripts/rmx-master`, read MCP tools); no
  filesystem search from `/`, ever (red-244 breached it); no tests run.
- **Orient first:** a memory recall on the mod transport and the generated surface; context
  lookups on `verbs.py` (`verb_schema`, `VERBS`), `verbs_host.py`, `hooks.py`
  (`render_managed`); a registry search on the generated-config family; name what you found.
- **Time box:** 60 active minutes; report when done or blocked.

limits: tool_calls=200 commits=4 lane_runs=1 active_min=60

## Amendments {#amendments}
