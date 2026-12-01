---
gmd: "0.1"
id: agent-brief-green-241
title: "Brief: green-241 (ch-builder, GREEN, Sonnet), POP row 6 mod start: task 24.1's store runtime identity to red-241's tests"
tags: [agent-brief, green, plan-24, daemon, identity]
metadata:
  node_type: brief
  created: 2026-12-01
---

# green-241: 24.1 GREEN {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-241, `ch-builder` in the **GREEN** role (a feature's first build, L415: RED and GREEN
in separate hands). Make red-241's committed tests pass with concrete `src/` code. **You write no
test and change none** (separation of duties); a test you think is wrong goes to the lead, by
message. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-241`, branch `green-241`, base `92229e25`
  (red-241's head: its tests and notes). Merge master for the spec's `#amend-l419` first.
- **Read first:** the spec `workflow/plans/plan-24-mod-transport-tasks/task-24.1-store-runtime-identity.md`
  (R1-R7, `#amend-l419`); RED's notes `workflow/implementation_summaries/task-24.1-red-notes.md`;
  the tests `tests/test_store_identity.py` and RED's rows in `tests/test_verb_parity.py`.
- **Build:** `daemon.write_identity` at `serve_forever` after the socket bind (R2), the atomic write
  (R3: tmp + fsync + `os.replace`, `0o600`, a failure logged and serving goes on), the stop rewrite
  (R4), `verbs.verb_schema` / `verb_schema_hashes`, the `rmx_store_identity` verb and its
  `rmx daemon identity [--json]` twin in `CLI_MAP` (R5), the hash on ping (R6), and R7. A new verb
  and CLI command change generated files (the CLI tree, `tools/split_maps/cli.json`, docs): regenerate
  them with the repo's own scripts and include the checks that read them.
- **Rulings:** L419 (RED's seven spec issues: the tmp path in the log line; `heartbeat_age_s` and
  `consistent` are `null` with no heartbeat / no live daemon; `project_root` and `store_name`);
  L405; L415; L416 (your limits below).
- **Tests:** run once at your committed sha on a lane (`LANE_GROUP=B scripts/lane-mini.sh <clone>
  <sha> green241-run1 tests/test_store_identity.py tests/test_verb_parity.py
  tests/test_surface_parity.py tests/test_mcp_parity.py` plus the generated-file checks); read
  the verdict line. Daemon tests use a short `mkdtemp()` root. Re-run only for a test you fixed
  code for.
- **Hard rules:** read-only against every live store (lookups via
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` or the read-only MCP tools); no
  filesystem search from `/`; tests only on a lane at a committed sha; never a dev-venv `rmx`
  against a live store.
- **Orient first:** a memory recall on "daemon identity file ping"; context lookups on
  `_op_ping`, `_process_identity`, `serve_forever`, `verbs.Verb`; a bug-registry search on the
  `daemon-concurrency` family (bug-208's write); name what you found.
- **Artifact:** the code and `workflow/implementation_summaries/task-24.1-store-runtime-identity.md`
  (one page, the self-audit answers). Report as text when done or blocked. Time box 120 active
  minutes.

limits: tool_calls=400 commits=30 lane_runs=12 active_min=120

## Amendments {#amendments}

None yet.
