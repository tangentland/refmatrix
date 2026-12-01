---
gmd: "0.1"
id: agent-brief-arch-242
title: "Brief: arch-242 (ch-architect, Opus): ADR 0008, the two-tier verb host (task 24.2 d12 / R12)"
tags: [agent-brief, adr, mod, plan-24]
metadata:
  node_type: brief
  created: 2026-12-01
---

# arch-242: ADR 0008, the two-tier verb host {#root}

rel: implements -> [[plan-of-plans#queue]]

You are arch-242, `ch-architect`. Task 24.2's d12 requires an ADR, lint-clean and Accepted before
24.2's GREEN builds (R12). You write it as **Proposed**; the user accepts it (as ADR 0007, L226).
You write no `src/` and no test. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-242`, branch `arch-242`, base master (the
  dispatch names the sha).
- **Read:** the approved spec `workflow/plans/plan-24-mod-transport-tasks/task-24.2-daemon-verb-host-http.md`
  whole (d1-d12, R1-R13); plan-24 `#goals`, `#decisions` (D2, D3, D4, D7, D9), `#reprobe` row 21;
  `docs/architecture/explorations/` claude-code-mod-transport (`#http-tiers`,
  `#http-verbs-only`, `#verb-host-absent`); ADRs 0006 and 0007 for form and layering; 24.3's spec
  where the hub tier is named; red-242's notes in its clone
  `/Volumes/littlebig/refmatrix-red-242/workflow/implementation_summaries/task-24.2-red-notes.md`
  (`#spec-issues`). Rulings L355, L357, L361, L364, L365.
- **Write:** `docs/adr/0008-<slug>.md` (GMD: frontmatter, `{#anchor}` on every heading, `rel:`
  edges to plan-24, the 24.2 spec, ADR 0006 and 0007): the decision as the spec makes it (a
  per-store HTTP socket serving verbs only, run in the daemon with no self-dial, on bounded lanes
  of its own; the hub tier as 24.3's; raw ops stay on `rmxd.sock`; the session required; the
  25 s synchronous budget and submit-then-poll; idempotency keys in the write's own transaction),
  the alternatives refused and why, the consequences (a second public surface; what an upgrade
  keeps, D9's kept line protocols). Add the `docs/adr/0000` row and the `docs/INDEX.md` row. The
  ADR records what the spec decided; where it must decide something the spec left open, it says
  so and names it as a question for the lead.
- **Also:** for each of red-242's 8 spec issues, one line: your proposed answer (architectural:
  in the ADR; wire shape or test detail: for the spec), so the lead can rule them with the ADR.
- **Lint:** `python3 tools/gmd/lint.py` on your files, then `./scripts/lint-gmd.sh` (repo scope,
  exit 0: zero errors, zero warnings).
- **Artifact:** branch commits; report as text: the ADR path and sha, the questions it raises,
  the 8 proposed answers.
- **Hard rules:** read-only against every live store (`scripts/rmx-master`, read MCP tools); no
  filesystem search from `/`; no tests run (none are needed).
- **Orient first:** a memory recall on the verb host and the mod transport; context lookups on
  `daemon.py` (`OPS`, `_handle`, the pool) and `verbs.py` (`_call`); name what you found.
- **Time box:** 60 active minutes; report when done or blocked.

limits: tool_calls=200 commits=10 lane_runs=0 active_min=60

## Amendments {#amendments}
