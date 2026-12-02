---
gmd: "0.1"
id: agent-brief-green-243
title: "Brief: green-243 (ch-builder, GREEN, Sonnet): task 24.3, hub HTTP discovery"
tags: [agent-brief, green, plan-24, mod]
metadata:
  node_type: brief
  created: 2026-12-02
---

# green-243: task 24.3, GREEN {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-243, `ch-builder` in the **GREEN** role for a **feature** (L414/L415, L379): make
red-243's tests pass. **Never change a test RED wrote.** An existing test that enumerates verbs or
tiers, or encodes behaviour the spec changes, is the lead's to edit (L421 (7)): send the test, its
E line and the requirement, and go on. Your summary declares `kind: feature GREEN`. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-243`, branch `green-243`, base red-243's
  notes commit `8977a39c` (tests at `4b3c32c9`, on master `c200125f`). Lane group B, at most 2
  runs at a time, never slot 7.
- **Read:** the spec `workflow/plans/plan-24-mod-transport-tasks/task-24.3-hub-http-discovery.md`
  whole; L438 (1)-(7) in master's `workflow/ledgers/rulings.md` (read with
  `git -C /Users/tholley/claude_tools/refmatrix show master:workflow/ledgers/rulings.md`), which
  settle RED's issues and govern where the spec differs; RED's notes
  `workflow/implementation_summaries/task-24.3-red-notes.md` (every test, its AC, its E line);
  ADR 0008 (the two-tier verb host); 24.2's summary `task-24.2-daemon-verb-host-http.md` (`httpsock`,
  `run_request`, the error map) and 24.2a's (`tier`, `Caller`, the per-action `writes`).
- **Build:** the hub tier as the spec and L438 say: `hub-http.sock` (R1, `rmx hub status --json`);
  `rmx_discover` + `rmx discover` (R2, `rmx_bin` in every state); `store_for_cwd` as
  `discovery.resolve_root`'s one walk (R3, L438 (5)); global memory on the hub (R4, the hub-level
  scope check); the hub-tier verbs with in-process dispatch (R5, `rmx_canon`'s per-action tier);
  the `hub-verb` pool (R7); telemetry (R8); the 25 s clamp and the hub-served set as data in the
  verb declaration (R9, L438 (2)). Converge repeated shapes into one helper.
- **Run:** RED's file, the tests of every file you touch, `tests/test_verb_parity.py` and
  `tests/test_import_layering_census.py`, at your committed sha, on a lane, in the foreground
  (Bash timeout 600000), never `run_in_background` (bug-487). Re-run only what a change touched.
  Tallies from the log's verdict line; failures compared by E line.
- **Artifact:** branch commits; `workflow/implementation_summaries/task-24.3-hub-http-discovery.md`
  (what changed, each AC with its test and tally, the self-audit answers, `#open`). Report as text.
- **Hard rules:** read-only against every live store (`scripts/rmx-master`, the read-only MCP
  tools); no filesystem search from `/`; hubs and daemons under a short `mkdtemp()` root; never
  bind a socket outside the test root; never export `REFMATRIX_ROOT`.
- **Orient first:** a memory recall on the hub HTTP tier, discovery and global writes; context
  lookups on `hub.py` (`Hub.run`, `OPS`, `_hub_rpc`), `discovery.py`, `verbs.py`, `mcp.py`
  (`_resolve_root`, `_resolve_project_root`); a registry search on daemon-concurrency,
  budget-latency and bug-389, bug-471; name what you found.
- **Time box:** 240 active minutes; report when done or blocked.

limits: tool_calls=500 commits=40 lane_runs=12 active_min=240

## Amendments {#amendments}

2026-12-02 (lead): 3 more lane runs to diagnose and fix the leaked global daemon in the held-hub 25 s test (bug-229 leak check), then one clean run of `tests/test_hub_http.py`; re-written after the first copy was lost uncommitted, and 2 more for the leak fix (lane_runs 17).

limits: lane_runs=17
