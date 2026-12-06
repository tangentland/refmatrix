---
gmd: "0.1"
id: agent-brief-green-247
title: "Brief: green-247 (ch-builder, Sonnet): 24.7's GREEN, distribution (make red-247's tests pass)"
tags: [agent-brief, green, plan-24, mod]
metadata:
  node_type: brief
  created: 2026-12-06
---

# green-247: GREEN for 24.7 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-247, `ch-builder` in the **GREEN** role for a **feature** (24.7, distribution;
L476, L500): make red-247's tests pass. **Never change a test RED wrote** (its tests in
`tests/test_mod_operator.py`, `test_mod_gates.py`, `test_modgen.py`, `test_verb_parity.py`,
`test_instruction_units.py`, `test_verb_host_http.py`, `mod/tests/client.test.ts`,
`handshake.test.ts`). A test you think is wrong goes to the lead with its E line and the
requirement; go on with the rest. Your summary declares `kind: feature GREEN`. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-247`, branch `green-247`: red-247's tests
  with master merged; the dispatch names the sha. Lane group B, at most 2 runs at a time, never
  slot 7.
- **Read:** the spec `workflow/plans/plan-24-mod-transport-tasks/task-24.7-distribution.md`
  whole, above all `#rev-2026-12-05`, `#rev-answers` (L500: q3 the marketplace `version`
  rendered by `modgen`; q4 `claude plugin tag`, `rmx--v<version>`; q7 the project switch),
  `#rev-batch6` (R4's refusal is not built) and **`#red-rulings` (D1-D7: they govern where the
  spec was open)**; RED's notes `workflow/implementation_summaries/task-24.7-red-notes.md`;
  `eval/mod_probe/batch6/batch6-results.md`; 24.5's and 24.6's summaries; `mod/` and `modgen.py`
  as merged.
- **Build:** what the spec's `#files` names: `src/refmatrix/modctl.py` and the CLI member (`rmx
  mod status|enable|disable` in `INTERNAL_CLI`, L423); `modgen` rendering `plugin.json`'s
  version, `mod/src/version.ts` and the marketplace entry from `pyproject.toml`, and `--check`'s
  tree allowlist (d10); the client's two headers; the release skill's tag step and the compiled
  instructions file regenerated in the same commit (under 10,000 B); the README section; the
  rendered CLI tree in `docs/ARCHITECTURE.md` (bug-512). Nothing else.
- **Isolation:** no plugin install, marketplace add or settings edit on this machine; anything
  that runs `rmx mod enable` runs under a scratch `CLAUDE_CONFIG_DIR` and `HOME`.
- **Run:** RED's files and the tests of every file you touch, at your committed sha, on the local
  lane (`scripts/lane-local.sh`), in the foreground (Bash timeout 600000), never
  `run_in_background`. The TS tests run through `tests/test_mod_gates.py`, and their per-test
  lines with `claude plugin test mod` on a `git archive` of the committed sha in the scratchpad
  (bug-559). No test run on an uncommitted tree. Re-run only what a change touched. Tallies from
  the log's verdict line; failures compared by E line. A test you add for behaviour RED did not
  pin is listed in your summary with how it was seen failing.
- **Artifact:** branch commits; `workflow/implementation_summaries/task-24.7-distribution.md`
  (what changed, each AC with its test and tally, the self-audit answers, `#open`). Report as text.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never
  export `REFMATRIX_ROOT`; no network installs; caller lists from `rg -n` (bug-526); commit any
  edit before switching branches.
- **Orient first:** a memory recall on 24.7, the plugin load order and the release steps;
  context lookups on `modgen.py`, `upgrade.deploy_root`, `compose.Backup`, `verbs.INTERNAL_CLI`;
  a registry search on the `generated-config` family (bug-199's atomic write, bug-008's
  foreign-tree write); name what you found.
- **Time box:** 240 active minutes; report when done or blocked.

limits: tool_calls=550 commits=36 lane_runs=10 active_min=240

## Amendments {#amendments}
