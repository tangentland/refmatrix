---
gmd: "0.1"
id: bsd-0910-fb4ae5f9
title: "ch-bsd release pass over v0.90.4..fb4ae5f9 (the release after 0.90.4): DIRTY, 1 BULLSHIT, 5 SKETCHY, 2 MEH"
tags: [ch-bsd, release, report]
metadata:
  node_type: report
  created: 2026-12-03
---

# bsd-0910: release pass over v0.90.4..fb4ae5f9 {#root}

rel: evidence-for -> [[bsd-open-findings#open-table]]

Agent bsd-0910 (brief `workflow/agents/bsd-0910.md`), 2026-12-03. Verdict **DIRTY**: 1 BULLSHIT,
0 GATE, 5 SKETCHY, 2 MEH. Lane runs: `bsd-0910-int1` (218 passed), `bsd-0910-int2` (136 passed),
`bsd-0910-probe1` at probe commit `9632bf4c` (B1's two probes passed; the census test failed,
proving the census omits `snapshot_read`). No full suite (the gate's runs after the go / no-go). {#summary}

## BULLSHIT {#bullshit}

**0910-B1:** `daemon.py` `_op_snapshot_read` calls `_read_with_fallback(d, partition, fn)` without
`private=True`; inside the verb host `verbs.snapshot_read` sends every verb read there (all of
`rmx_scan_prompt`, `rmx_graph` recall/stats/describe, `rmx_memory` list/get/search, `rmx_focus`,
`rmx_matrix`), so each holds the shared mirror lock for its whole run; probe: a second reader's
non-blocking try returned `[False]`. The class fix's census (`_daemon_read_census`,
`tests/test_read_path_partition_and_budget.py`) walks `dm.OPS` only, not `INPROC_OPS`.
Consequence: every in-host read blocks the daemon's other mirror reads (`rmx verb run` today;
every mod read from 24.5). Raised from SKETCHY as an independent recurrence of
bsd-pattern-long-read-under-the-mirror-lock after its class fix merged. Fix: `private=True` (or
measured), and the census over `INPROC_OPS` with a planted must-fail case. question SA-3, SA-6;
prior `bsd-pattern-long-read-under-the-mirror-lock#class-fix`; reach not-reached; class
retrieval-miss. {#b1}

## SKETCHY {#sketchy}

- **0910-S1:** CF1's check exempts `curator status` on a false premise: `cli/hub_cmds.py`
  prints the curator verb's warnings with `err=True` on the UserPromptSubmit path (`|| true`).
  Fix: REPORTED, or make the exemption's text true (CF1 spec, ADR 0007, `test_hook_wiring.py`). {#s1}
- **0910-S2:** 26.10's D6 steps 1-3 (the draft feedback map, Q192) have no owner; the live
  MEMORY.md is 24,768 chars against the 24,000 cap with 128 feedback lines. {#s2}
- **0910-S3 (docs):** ADR 0008 `#engine-no-verbs` / `#host-registration` are false: the hub's
  `httpsock.load_host` imports `refmatrix.verbs_host` by name. {#s3}
- **0910-S4 (docs):** `verbs.py` names the MCP tool `rules_check`; it is `rmx_rules_check` (L443). {#s4}
- **0910-S5 (docs):** CF1's `#specs-changed` reached neither target: 26.10 D3's "no fleet dir
  changes" and plan-33 33.2's second `jsonl_ledger` writer (`hook_reports.record`). {#s5}

## MEH {#meh}

- **0910-M1:** `verbs_host.py` marks a class-None write `released` on an in-process dispatch
  timeout while the op runs on; a retry with the same key runs again (d10). Not live before the mod. {#m1}
- **0910-M2:** fix-487's `open_agents` takes 0.47-0.59 s on a copy of the live ledger (0.002 s at
  v0.90.4), at every SessionStart `recall-state` and watch tick. {#m2}

## Checked and holds {#holds}

fix-498 and fix-499 folds landed; bug-528 says nothing on the first SessionStart after a deploy
(a copy of the live state); the dev MEMORY.md render is byte-identical; `modgen --check` exits 0;
lint clean; L446's timeouts match; fix-467b holds on 155 live launch rows; new test names describe
behaviour. OPEN rows to close: 0904-B1, 0904-B2, 0904-CF1 (`def8f700`), 267-S1 (`47a4bb64`). {#holds-body}
