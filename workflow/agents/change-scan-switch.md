---
gmd: "0.1"
id: agent-brief-change-scan-switch
title: "Brief: change-scan-switch (ch-builder, change, Sonnet): the scan-prompt on/off switch (L423 (1))"
tags: [agent-brief, change, hooks, scan-prompt]
metadata:
  node_type: brief
  created: 2026-12-01
---

# change-scan-switch: the scan-prompt on/off switch {#root}

rel: implements -> [[ledger-rulings#rulings]]

You are change-scan-switch, `ch-builder` on a **change** (L423 (1): pause scan-prompt so it can be
compared with tool-keyed injection, POP row 7). One agent, no red run (L413). **The test is the
lead's (L418): do not change it.** Your summary declares `kind: change`. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-change-scan-switch`, branch `change-scan-switch`
  (the lead's test `624d34f6`; the lead merges master into it after 24.2a's merge, and the
  dispatch names the sha). Lane group B, at most 2 runs at a time, never slot 7.
- **Read:** L423 in `workflow/ledgers/rulings.md`; the lead's test at the end of
  `tests/test_scan_prompt_dedup.py` (`test_the_scan_prompt_switch_pauses_only_the_hook_entry`,
  log `lead-scanswitch-control2.log`: its controls pass at base, it stops at `rmx switch`);
  `cli/learn_cmds.py` and `learn_switch.py` (the pattern); 24.2a's scan verb as merged.
- **Build:**
  - `rmx switch NAME [status|on|off] [--global]`; bare `rmx switch NAME` is status. NAME comes
    from one table of switchable injection points, `scan-prompt` today (row 7's tool-keyed
    points join it later). Converge the marker logic with `learn_switch` into one helper rather
    than copying it; `rmx learn` behaves as today.
  - Markers: store `<store>/switches/scan-prompt.off`; global `<rmx home>/switches/scan-prompt.off`,
    rmx home = `RMX_HOME`, else `~/.refmatrix` (`taxonomy.user_home`'s rule). Either one turns
    it off. An unreadable marker is said on stderr and in status, never read silently.
  - Status: `ON`/`OFF`, the rule that decided it, both marker paths, and
    `last flip: <ISO time> <on|off> (<store|global>)` from one appended JSON line per flip (the
    store's log and the rmx home's; status shows the newest).
  - Off pauses only the scan-prompt output of the generated UserPromptSubmit entry. The gate is
    in `verbs.scan_prompt` (24.2a's `rmx_scan_prompt`): with the switch off, a call that is a
    push (`caller.push_caller()`) AND whose invocation is `hook` or `mod`
    (`telemetry.invocation_source()`) answers no text and writes nothing, so the mod's
    `prompt.submit` inherits it. The invocation decides, not the push: the CLI marks every
    text render a push (24.2a's `scan_cmds`), and an explicit `rmx scan-prompt` still answers.
    The curator line on that entry still prints. **No change to the hook generator or
    `.claude/settings.json`.**
  - `switch` is an operator command, not an agent verb: list it as learn is in `verbs.py`'s
    internal-decision table so the verb-parity test stays green.
- **Run:** the lead's test and the tests of every file you touch (with `tests/test_verb_parity.py`
  if `verbs.py` changes, and the learn switch tests if `learn_switch` changes), once, at your
  committed sha, on a lane; tallies from the log.
- **Artifact:** branch commits; `workflow/implementation_summaries/change-scan-switch.md` (what
  changed, tests with E lines, the self-audit answers). Report as text.
- **Hard rules:** read-only against every live store (`scripts/rmx-master`, read MCP tools); no
  filesystem search from `/`; daemon tests under a short `mkdtemp()` root.
- **Orient first:** a memory recall on the learn switch and scan-prompt injection; context lookups
  on `learn_switch.py`, `cli/scan_cmds.py`, `verbs.py` (the internal table); a registry search on
  the family; name what you found.
- **Time box:** 90 active minutes; report when done or blocked.

limits: tool_calls=250 commits=15 lane_runs=6 active_min=90

## Amendments {#amendments}
