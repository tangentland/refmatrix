---
gmd: "0.1"
id: agent-brief-green-6d
title: "Brief: green-6d (ch-builder, Sonnet): GREEN for task-6d, the bus wake (0.93.0 with L530; make red-6d's tests pass)"
tags: [agent-brief, green, feature, mod, bus, hub]
metadata:
  node_type: brief
  created: 2026-12-06
---

# green-6d: GREEN for the bus wake {#root}

rel: implements -> [[task-6d-bus-wake#files]]

You are green-6d, `ch-builder` in the **GREEN** role for a **feature's first build** (task-6d, approved L529; it ships in 0.93.0, L530): make red-6d's tests pass. **Never change a test RED wrote**; a test you think is wrong goes to the lead with its E line and the requirement. Your summary declares `kind: feature GREEN`. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-6d`, branch `green-6d`: red-6d's tests with master merged; the dispatch names the sha. `scripts/lane-mini.sh` first, else `scripts/lane-local.sh` (group B); at most 2 runs at a time, never slot 7.
- **Read:** the spec `workflow/plans/task-6d-bus-wake.md` whole (D1-D11 are the requirement; `#files` is your file list); L527, L529, L530 in `workflow/ledgers/rulings.md`; RED's notes `workflow/implementation_summaries/6d-red-notes.md`; `eval/mod_probe/batch9/batch9-results.md` and `batch10/batch10-results.md` (R1 and R2 passed: `$.prompt.submit` wakes an idle session; `$.session.send({ to: { agentId } })` starts an idle agent's turn and resolves `isDelivered`); ADR 0008 `#lanes-five` and `#amendments`; `mod/tests/support.ts`.
- **Build:** what D1-D11 specify, in the files `#files` names, nothing else: `rmx_bus_wait` (hub tier, `hub-wait` lane), `bus_pub`'s origin columns, the echo filter, floors and cursors, the render and its `bus_wake` budget, the counted full-queue drop, retention of `session:` channels, `rmx bus wait`, and `mod/src/wake.ts` with its option, idle tracking, at-least-once acks, rate bounds, failure lines and `/clear` handling; `mod/src/generated/*` by `modgen --write`; `docs/INTEGRATION.md` (the bus). A `session.send` that resolves `isDelivered: false` takes AC-11's fallback.
- **Run:** RED's tests and the tests of every file you touch (`tests/test_bus.py`, `test_hub_http.py`, `test_bus_retention.py`, `test_recall_hook_budget.py`, `test_verb_parity.py`, the mod's through `tests/test_mod_gates.py`), at your committed sha, on a lane, foreground (Bash timeout 600000); the TS per-test lines with `claude plugin test mod` on a `git archive` of the committed sha in the scratchpad (bug-559). No run on an uncommitted tree. Tallies from the log's verdict line. `./scripts/lint-gmd.sh` clean; `modgen --check` clean.
- **Artifact:** branch commits; `workflow/implementation_summaries/green-6d.md` (what changed, each RED test with its tally, the self-audit answers, `#open`). Report as text, and send it to the lead with SendMessage.
- **Hard rules:** read-only against every live store (the live hub and `~/.refmatrix/bus/` included); test hubs on short `mkdtemp()` roots; no plugin install, no `rmx mod enable`, no settings edit; no filesystem search from `/`; never export `REFMATRIX_ROOT`; caller lists from `rg -n` (bug-526); commit any edit before switching branches.
- **Orient first:** a memory recall on the bus, the mod's handshake and timers; context lookups on your files; a registry search on Families `daemon-concurrency` and `memory-session` for the bus; name what you found.
- **Time box:** 180 active minutes; report when done or blocked. The auto-mode classifier has been intermittent: retry a no-verdict call once, then message the lead and wait.

limits: tool_calls=500 commits=24 lane_runs=8 active_min=180

## Amendments {#amendments}
