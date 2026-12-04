---
gmd: "0.1"
id: agent-brief-arch-245
title: "Brief: arch-245 (ch-architect, Opus): 24.5's spec revision for build (L443's carried items, checked against 0.91.0, the RED list)"
tags: [agent-brief, spec, plan-24, mod]
metadata:
  node_type: brief
  created: 2026-12-04
---

# arch-245: 24.5 ready for RED {#root}

rel: implements -> [[plan-of-plans#queue]]

You are arch-245, `ch-architect`. 24.5 (the mod core) is a **feature** whose spec is approved
(L365); you revise it for build (L476). RED and GREEN follow in separate hands. You write no
`src/`, no `mod/` code and no test. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-245`, branch `arch-245`, base master (the
  dispatch names the sha).
- **Read:** `workflow/plans/plan-24-mod-transport-tasks/task-24.5-mod-core.md` whole; L443 (its
  24.5 clauses: d16 and AC-14 read "every synchronous request and every poll"; R4's edit list is
  plugin, URL and socket path; the prefilter read from the project's sidecar at the handshake;
  `target = {socketPath, tier}`), L361, L365, L476 in `workflow/ledgers/rulings.md`; plan-24
  `#reprobe` (rows 17, 21, 23, 24 are `to probe`, the lead's, read before 24.5 merges); what
  0.91.0 built: `src/refmatrix/verbs_host.py`, `httpsock.py`, `modgen.py`, `mod/src/generated/*`,
  `mod/` as it stands, and the 24.2-24.4 implementation summaries.
- **Write:** the spec revised in place, one `#rev-2026-12-04` table: (1) L443's carried items
  folded into d16, AC-14, R4 and wherever `target` and the prefilter appear; (2) every name,
  file, field and error the spec cites checked against 0.91.0 (`rg -n` over `src/` and `mod/`),
  each drift a row; (3) the RED test list: each AC mapped to its test file and name under
  `mod/tests/` or `tests/`, with the E line it fails with at HEAD; (4) what the re-probe rows
  could change, one line each. A choice L443 or the spec leaves open is a question, one line.
- **Lint:** `python3 tools/gmd/lint.py <file>`, then `./scripts/lint-gmd.sh` (exit 0).
- **Artifact:** branch commits; report as text: the spec sha, the drift rows, the RED list's
  size, the open questions.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; no tests
  run; caller lists from `rg -n` (bug-526); never export `REFMATRIX_ROOT`.
- **Orient first:** a memory recall on the mod core, the handshake and the mod probe facts
  (`reference_claude_code_mod_probe_facts_2_1_332`); context lookups on `verbs_host.py`,
  `httpsock.py`, `modgen.py`; name what you found.
- **Time box:** 120 active minutes; report when done or blocked.

limits: tool_calls=250 commits=8 lane_runs=1 active_min=120

## Amendments {#amendments}
