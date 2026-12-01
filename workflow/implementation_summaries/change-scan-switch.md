---
gmd: "0.1"
id: impl-change-scan-switch
title: "change-scan-switch: the scan-prompt on/off switch (L423 (1))"
tags: [implementation-summary, change, hooks, scan-prompt]
metadata:
  node_type: implementation-summary
  status: complete
  created: 2026-12-01
  author: change-scan-switch
---

# change-scan-switch: the scan-prompt on/off switch {#root}

rel: implements -> [[agent-brief-change-scan-switch#root]]
rel: implements -> [[ledger-rulings#rulings]]

kind: change

Branch `change-scan-switch` in `/Volumes/littlebig/refmatrix-change-scan-switch`, base
`c7537a4e` (master `17e754ef` merged over the lead's test `624d34f6`). One agent, no red run
(L413); the lead's test is unchanged (L418). Change commit `ee9bd3c3`. {#where}

## Orientation {#orient}

- Memory recall ("learn switch marker on off scan-prompt injection pause"): nothing returned.
- Context: `learn_switch.py` (the marker walk, `marker_state`, the #m-3 / r3 #m-2 unreadable
  rules), `cli/learn_cmds.py` (status display), `verbs.scan_prompt` as 24.2a merged it
  (`push_caller()`, `invocation_source()`), `verbs.INTERNAL_CLI` and its parity seed.
- Registry, by mechanism (an unreadable marker read silently): bug-080 (status said "absent" for
  an unreadable marker; fixed by `marker_state`), reused here, not copied.

## What changed {#changed}

- **`refmatrix/switches.py` (new).** One table `SWITCHES` of switchable injection points
  (`scan-prompt` today). Markers `<store>/switches/<name>.off` and `<rmx home>/switches/
  <name>.off`, rmx home from `taxonomy.user_home` (`RMX_HOME`, else `~/.refmatrix`); either turns
  the point off (rules `store-marker`, `global-marker`, `default`). `set_on` flips the marker,
  then appends one JSON line (`at` ISO UTC, `switch`, `state`, `scope`, `marker`) to that scope's
  `switches/flips.jsonl`; `last_flip` returns the newest line for the switch across both logs and
  counts unreadable logs and malformed lines as problems.
- **`learn_switch.py`: one marker walk.** `first_marker(markers)` (first present rule, and the
  read failures met on the way) and `write_marker(marker, on, body)` are the shared helpers;
  `decision()` and `set_enabled()` now call them, so `rmx learn` behaves as before and the
  unreadable rule cannot drift between the two switches. The module still imports only stdlib
  (its tested property).
- **`rmx switch NAME [status|on|off] [--global]`** (`cli/learn_cmds.py`); bare is status. Status
  prints `ON`/`OFF` with the rule, what the switch pauses, both marker paths with their state
  (`present`, `-`, `UNREADABLE`), and `last flip: <ISO> <on|off> (<store|global>)` or `none`. An
  unreadable marker or flip log is printed in the status AND on stderr. `--global` with status
  is a usage error. A flip whose log append fails exits 1 saying the marker was written first.
- **The gate, `verbs.scan_prompt`.** After the empty / agent-message check: when
  `push_caller()` is set and `invocation_source()` is `hook` or `mod`, the switch is read; off
  returns `{text: "", blocks: [], warnings}` before any query row, event, capture record or
  hold-out. An unreadable marker is printed on stderr and carried on the call's `warnings`. An
  explicit `rmx scan-prompt` (invocation not hook/mod) still answers. No change to the hook
  generator or `.claude/settings.json`: the curator line on that entry is a separate command.
- **Classification.** `("switch",)` in `verbs.INTERNAL_CLI` (quoting the 2026-10-06 decision)
  and in `tests/test_verb_parity.py`'s `_INTERNAL_SEED` (the exact-set pin requires both).
- **`tools/split_maps/cli.json`:** `switch` under `learn_cmds`, and the three new symbols.

## Census of sites {#census}

- Marker walks: `learn_switch.decision` and `switches.state`, both through `first_marker`.
  The hook copies of the learn toggle (`search_hooks.py` rewriter / rmxgrep / rmxrg, shell `[ -f ]`
  tests baked from `learn_switch` constants) are a different medium and untouched.
- Marker writes: `learn_switch.set_enabled` and `switches.set_on`, both through `write_marker`.
- Scan-prompt entry points: the generated hook (CLI `scan-prompt` with `RMX_INVOCATION_SOURCE=hook`
  under the CLI's push caller), the mod's `prompt.submit` (caller with `invocation="mod"`), an
  explicit `rmx scan-prompt` and the MCP `rmx_scan_prompt` (no push caller, or not hook/mod). All
  go through `verbs.scan_prompt`; the gate is there once.

## Tests {#tests}

The lead's test, run once at `ee9bd3c3`, with the tests of every touched file:

| log | files | tally |
|---|---|---|
| `scanswitch-run1-scan` | `test_scan_prompt_dedup.py`, `test_use_observations.py` | 96 passed in 198.50s, exit 0 (mini slot rmxtest1, sha `ee9bd3c3`); 96 collected, the lead's test both params (`[store]`, `[global]`) among them, no skip or xfail in the file |
| `scanswitch-run1-switch` | `test_verb_parity.py`, `test_learn_switch.py`, `test_learn_toggle_hook.py`, `test_learn_toggle_sites.py`, `test_split_module.py` | 261 passed in 14.73s, exit 0 (mini slot rmxtest2, sha `ee9bd3c3`) |

## Self-audit {#self-audit}

SA-1 real: `python -m refmatrix.cli switch scan-prompt` on a throwaway store and `RMX_HOME`
(`mkdtemp` under `/private/tmp/claude-501`, dev code via `PYTHONPATH`): status `ON (rule:
default)`, `last flip: none`; `off --global` -> status `OFF (rule: global-marker)`, `last flip:
2026-12-01T19:30:48.051726+00:00 off (global)`; a hook push (`RMX_INVOCATION_SOURCE=hook rmx
scan-prompt`, an envelope on stdin) while off -> 0 bytes, and the store dir held only `cli.log`
(the CLI wrapper's own invocation row); `on --global` -> `last flip: ... on (global)`; a store
marker under a `chmod 000` dir -> status `ON (rule: default)` with `marker UNREADABLE ...
PermissionError` in the status and on stderr, the store marker shown `UNREADABLE`. {#sa-1}

SA-10 power: N/A, `kind: change` (L413): no red run. The lead's test stopped at base on
`E AssertionError: ((), '', "... Error: No such command 'switch'.")`
(`lead-scanswitch-control2.log`, both params). {#sa-10}

SA-8 handoff: none. Row 7's tool-keyed points join `SWITCHES` when they exist (L423 (2)); no
code is waiting for them. {#sa-8}
