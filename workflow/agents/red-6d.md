---
gmd: "0.1"
id: agent-brief-red-6d
title: "Brief: red-6d (ch-builder, Sonnet): RED for task-6d, the bus wake (0.93.1, L527, L529)"
tags: [agent-brief, red, feature, mod, bus, hub]
metadata:
  node_type: brief
  created: 2026-12-06
---

# red-6d: RED for the bus wake {#root}

rel: implements -> [[task-6d-bus-wake#red]]

You are red-6d, `ch-builder` in the **RED** role for a **feature's first build** (task-6d, approved L529): you write the tests; a separate GREEN makes them pass and never changes them. **You write no `src/` or `mod/src/` code.** {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-red-6d`, branch `red-6d`, base master (the dispatch names the sha). `scripts/lane-mini.sh` first, else `scripts/lane-local.sh` (group B); at most 2 runs at a time, never slot 7.
- **Read:** the spec `workflow/plans/task-6d-bus-wake.md` whole (`#gates`, `#decisions` D1-D11, `#census`, `#ac-method`, AC-1 to AC-15, `#red`, `#files`, `#risks`); L527, L529 in `workflow/ledgers/rulings.md`; `eval/mod_probe/batch9/batch9-results.md`; `src/refmatrix/bus.py`, `hub.py` (`_op_bus_*`, the bus retention tick, the HTTP lanes), `verbs.py` (`rmx_bus_*`), `verbs_host.py`, `hook_budget.py` (`CHANNEL_BUDGET_BYTES`); `mod/src/health.ts`, `handshake.ts`, `session.ts`, `status.ts`, `index.ts`; `mod/tests/support.ts` (the kit) and an existing mod test for its shape; `tests/test_bus.py`, `tests/test_hub_http.py`, `tests/test_bus_retention.py`, `tests/test_recall_hook_budget.py`.
- **Write:** the RED list in `#red`, extending the files it names (parametrize variants); `mod/tests/wake.test.ts` and `clear.test.ts` for AC-10 to AC-15. Each AC's test kills the mutation the AC names.
- **The fixture (the lead's ruling, the repo is public):** the lead put a copy of the live bus at `/Volumes/littlebig/refmatrix-red-6d/workflow/review-output/bus-copy.db` (gitignored; open it read-only). `tests/fixtures/bus_wake_rows.json` keeps the four rows' real structure (ids, seq, channel shape, `reply_to`, type, sender, ts, body LENGTH and line count) but replaces every body with same-length filler, and every project or person name not `refmatrix` with `proj-a`, `proj-b`, `sender-a`. No real body text leaves the copy.
- **Seen failing:** each test at your committed sha, for the reason it names; record the EXACT E line beside `#red`'s predicted one. Python through the lane; the TS tests through `tests/test_mod_gates.py` on the lane, and their per-test lines with `claude plugin test mod` on a `git archive` of the committed sha in the scratchpad (bug-559). A spec gap or a wrong prediction is a numbered issue in your notes; you change no ruling.
- **Artifact:** commits; `workflow/implementation_summaries/6d-red-notes.md` (each test's node id, AC, predicted and actual E line, the mutation it kills). Report as text, with a one-page summary.
- **Hard rules:** read-only against every live store (the live `~/.refmatrix/bus/` included: use only the copy); test hubs on short `mkdtemp()` roots; no plugin install or settings edit; no filesystem search from `/`; never export `REFMATRIX_ROOT`; caller lists from `rg -n` (bug-526).
- **Orient first:** a memory recall on the bus, `claude/channel`, bug-288 and bug-487; context lookups on `Bus`, `_op_bus_pub`, `CHANNEL_BUDGET_BYTES`, the mod kit; a registry search on Families `daemon-concurrency` and `memory-session` for the bus; name what you found.
- **Time box:** 150 active minutes; report when done or blocked. The auto-mode classifier has been intermittent: retry a no-verdict call once, then message the lead and wait.

limits: tool_calls=450 commits=20 lane_runs=6 active_min=150

## Amendments {#amendments}
