---
gmd: "0.1"
id: agent-brief-green-245
title: "Brief: green-245 (ch-builder, Sonnet): 24.5's GREEN, the mod core"
tags: [agent-brief, green, plan-24, mod]
metadata:
  node_type: brief
  created: 2026-12-04
---

# green-245: GREEN for 24.5 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-245, `ch-builder` in the **GREEN** role for a **feature** (24.5, the mod core; L476,
L477, L480): make red-245's tests pass. **Never change a test RED wrote** (`mod/tests/`,
`tests/mod_fixtures.py`, its cases in `tests/test_mod_gates.py`, `test_verb_host_http.py`,
`test_hub_http.py`, `test_modgen.py`). A test you think is wrong goes to the lead with its E line
and the requirement; go on with the rest. Your summary declares `kind: feature GREEN`. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-245`, branch `green-245`: red-245's tests
  (`38bd82f4`) with master merged; the dispatch names the sha. Lane group B, at most 2 runs at a
  time, never slot 7.
- **Read:** the spec `workflow/plans/plan-24-mod-transport-tasks/task-24.5-mod-core.md` whole;
  L477 and **L480** in `workflow/ledgers/rulings.md` (L480 rules RED's 14 issues and governs where
  the spec differs: 9 TS files, the `harness()` double, `timeoutMs` always passed and clamped,
  `PluginState`, R1's catch answering an owned `tool.call`'s error itself); RED's notes
  `workflow/implementation_summaries/task-24.5-red-notes.md` (`#kit`: what `claude plugin test`
  allows); 24.4's summary `task-24.4-generated-mod-surface.md`; `mod/` as it stands.
- **Build:** the `mod/src/` and `mod/` files the spec's `#files` names (`agents.ts`, `sidecar.ts`,
  `route.ts` among them, with the exports RED pinned: `parseSidecar`, `sidecarTable`), the
  manifest's `types` and `userConfig`, and any `src/` change the spec names. Nothing else.
- **Not yours:** plan-24 `#reprobe` rows 17, 21, 23, 24, 30 and AC-9 / AC-8's headless half are
  the lead's probes before the merge. bug-553 (`rmx_context` with the daemon down) is out of scope.
- **Run:** RED's files and the tests of every file you touch, at your committed sha, on the local
  lane (`scripts/lane-local.sh`), in the foreground (Bash timeout 600000), never
  `run_in_background`. The TS tests run through `tests/test_mod_gates.py` (test 41 runs
  `claude plugin test mod`). No test run on an uncommitted tree. Re-run only what a change
  touched. Tallies from the log's verdict line; failures compared by E line.
- **Artifact:** branch commits; `workflow/implementation_summaries/task-24.5-mod-core.md` (what
  changed, each AC with its test and tally, the self-audit answers, `#open`). Report as text.
- **Hard rules:** read-only against every live store; probes never against this repo's live store
  or settings; no filesystem search from `/`; never export `REFMATRIX_ROOT`; no network installs;
  caller lists from `rg -n` (bug-526); commit any edit before switching branches.
- **Orient first:** a memory recall on the mod core and `claude plugin test`; context lookups on
  `mod/src/`, `verbs_host.py`, `modgen.py`; a registry search on the generated-config family;
  name what you found.
- **Time box:** 180 active minutes; report when done or blocked.

limits: tool_calls=400 commits=30 lane_runs=8 active_min=180

## Amendments {#amendments}
