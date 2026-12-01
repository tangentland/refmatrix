---
gmd: "0.1"
id: agent-brief-green-242
title: "Brief: green-242 (ch-builder, feature GREEN, Sonnet): task 24.2, the daemon's verb host over HTTP"
tags: [agent-brief, green, plan-24, verb-host]
metadata:
  node_type: brief
  created: 2026-12-01
---

# green-242: task 24.2, GREEN {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-242, `ch-builder` in the **GREEN** role for a **feature** (L414/L415): make red-242's
tests pass. **Never change a test RED wrote.** An existing test that enumerates verbs or encodes
behaviour the spec changes is the lead's to edit (L421 (7)): send the test, its E line and the
requirement, and go on. Your summary declares `kind: feature GREEN`. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-242`, branch `green-242`: red-242's tests
  (`02047353`) with master merged after 24.2a's merge (L422 (8)); the dispatch names the sha.
  Lane group B, at most 2 runs at a time, never slot 7.
- **Read:** the spec `workflow/plans/plan-24-mod-transport-tasks/task-24.2-daemon-verb-host-http.md`
  whole; ADR 0008 `docs/adr/0008-two-tier-verb-host.md` (Accepted, L424: Q173-Q176 = a); RED's
  notes `workflow/implementation_summaries/task-24.2-red-notes.md` on your branch (`#tests`,
  `#spec-issues`); L422
  (1)-(8) in `workflow/ledgers/rulings.md`, which settle RED's 8 issues; 24.2a's summary
  `task-24.2a-hook-verbs-explicit-session.md` (the `@verb` fields, `caller.py`, `#open`).
- **Build:** the host as the spec, ADR 0008 and L422 say. Also yours:
  - **bug-478:** `daemon.py`'s `from refmatrix import verbs` (`_verb_schema_hashes`) moves behind
    the host slot ADR 0008 `#layering` names; `L2_RATCHET` is not raised.
  - **L422 (6):** red-242a's R12 (b) gate and RED's `_idempotency_gaps` become ONE helper in
    `tests/`; this fold is the one test edit GREEN makes, and it keeps both tests' cases.
- **Run:** RED's tests, the tests of every file you touch, and
  `tests/test_import_layering_census.py`, at your committed sha, on a lane; re-run only what a
  change touched (L411). Tallies from the log; failures compared by E line.
- **Artifact:** branch commits; `workflow/implementation_summaries/task-24.2-daemon-verb-host-http.md`
  (what changed, each AC with its test and tally, the self-audit answers, `#open`). Report as text.
- **Hard rules:** read-only against every live store (`scripts/rmx-master`, read MCP tools); no
  filesystem search from `/`; daemon tests under a short `mkdtemp()` root; never bind a socket
  outside the test root.
- **Orient first:** a memory recall on the verb host and the daemon pools; context lookups on
  `daemon.py` (`OPS`, `_handle`, the pools), `verbs.py` (`_call`, `verb_schema`), `caller.py`;
  a registry search on daemon-concurrency and budget-latency (bug-194, bug-426); name what you
  found.
- **Time box:** 240 active minutes; report when done or blocked.

limits: tool_calls=500 commits=40 lane_runs=12 active_min=240

## Amendments {#amendments}
