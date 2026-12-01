---
gmd: "0.1"
id: impl-task-24.1-store-runtime-identity
title: "Task 24.1 GREEN: the store runtime identity (identity.json, verb_schema, rmx_store_identity, ping hash)"
tags: [implementation-summary, green, mod, plan-24, task-24-1, identity]
metadata:
  node_type: implementation-summary
  status: complete
  created: 2026-12-01
---

# green-241: the store runtime identity {#root}

rel: implements -> [[agent-brief-green-241#root]]
rel: implements -> [[task-24.1-store-runtime-identity#requirements]]
rel: derives-from -> [[impl-task-24.1-red-notes]]

kind: feature GREEN (L415). Branch `green-241`, base `92229e25` (red-241's tests, no test changed).
Code head `3e6643cb` (tests ran there). Orient: memory recall on "daemon identity file ping" found
nothing; RED's notes name bug-208 (non-atomic handoff write, the mechanism R3 closes) and bug-028 /
task 4.6 (R7); no registry row covers `identity.json`. {#head}

## What was built {#built}

- `verbs.verb_schema()` / `verb_schema_hashes()` (R1): the export sorted by name, defaults JSON-safe
  (a non-serializable default by `repr`), one canonical sha256 helper for the whole set and each entry.
- `daemon.write_identity(d)` (R2, R3) at `serve_forever` right after `listen`: `build_identity` (one
  `_process_identity()`, the ONE binary resolver `launchctl._rmx_path`, no PATH lookup, R7), then
  `write_identity_file` (`identity.json.tmp.<pid>`, `0o600`, fsync, `os.replace`). A failure is ONE line
  with the tmp path and errno in `rmxd.log` and on stderr; serving goes on.
- `daemon.write_identity_stopped(d)` (R4) after the store closes: rewrites the in-memory record with
  `stopped_at` / `stopped_epoch`, only when the file on disk still names this pid and only when the
  start write succeeded. `os._exit` paths never reach it.
- `_op_ping` adds `verb_schema_hash` from the same once-computed hashes (R6); a failure rides the wire
  as `verb_schema_error`.
- Verb `rmx_store_identity` (`verbs.store_identity`) and twin `rmx daemon identity [--json]` (R5): the
  file plus `live{up,busy,pid,heartbeat_age_s}` and `consistent` (null when no daemon is up, per L419).
  No file: `VerbAbsentError` only when no daemon is up or booting; otherwise a plain `VerbError`.
- Regenerated: `docs/ARCHITECTURE.md` CLI tree (`scripts/gen-cli-tree.py`), `tools/split_maps/cli.json`
  (`daemon_identity` -> `daemon_cmds`).

## Census of sites {#census}

Mechanism "a record of the running daemon written beside the socket": the pid file (`serve_forever`,
plain `write_text`, unchanged: a one-integer file read by `rmxd.pid` readers, not this task's class),
the heartbeat (a touch). Mechanism "atomic file write": one function here (`write_identity_file`) used
by the start and the stop rewrite. `_process_identity` is read by ping and the record from the same
cache. The `which` rule is guarded by RED's R7 test.

## Tests {#tests}

- `green241-run1` at `3348fc44` (store_identity, verb_parity, surface_parity, mcp_parity,
  docs_generated, split_module, runtime_identity_surface, deploy_binary_identity): 1 failed, 360 passed.
  The failure was my docstring spelling `which rmx` (R7's guard, correct): E `AssertionError: daemon.py:
  ['    \`launchctl._rmx_path\` (...), never \`which rmx\` ...']`.
- `green241-run2` at `3e6643cb` (`tests/test_store_identity.py`): 14 passed. Logs in
  `workflow/review-output/`.

## Self-audit {#self-audit}

SA-1 real: throwaway store under `mkdtemp`, clone `src` on `PYTHONPATH`, no daemon: `rmx daemon identity
--json` -> `Error: this store has never recorded an identity: no .../identity.json and no daemon`, exit 1;
after `write_identity_file(build_identity(root))`: `rmx daemon identity` prints store `proj`, `daemon down
pid=None recorded pid=31562 consistent=None`, `verbs 40 schema b05a223d...`, file mode `-rw-------`.
A running daemon, the stop rewrite and the fast-exit are the lane tests' (real child daemons).
SA-10 power: RED's, `red-241-run5` at `b12f2a43` (RED notes `#tests`); not changed.
SA-8 handoff: none. 24.2 fills `http_socket` / `http_error` (null here, spec R2); the in-host live read
of R5 ("inside the 24.2 host") is 24.2's.
