---
gmd: "0.1"
id: agent-brief-fix-hooknoise
title: "Brief: fix-hooknoise (ch-builder, bug-fix group, Sonnet): bug-473 to bug-476, hook text and capture noise"
tags: [agent-brief, bug-fix, hooks, stm]
metadata:
  node_type: brief
  created: 2026-12-01
---

# fix-hooknoise: bug-473 to bug-476 {#root}

rel: implements -> [[plan-of-plans#bug-groups]]

You are fix-hooknoise, `ch-builder` on a **bug-fix group** (four rows, one mechanism: what the
hooks say and write per prompt and per tool call). One agent, no red run (L413-L415). **The tests
are the lead's (L418): do not change them.** Your summary declares `kind: bug fix`. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-fix-hooknoise`, branch `fix-hooknoise`, base
  master (the dispatch names the sha). Lane group B, at most 2 runs at a time, never slot 7.
- **Read:** the four registry rows (`workflow/bug_registry.md` `#bug-473` … `#bug-476`) and the
  lead's tests at the end of `tests/test_hook_wiring.py` and `tests/test_scan_prompt_dedup.py`
  (lane logs `lead-hooknoise-red*.log`: each fails for the reason it names; the `tool-pre` and
  `say` temp-name cases pass at base and guard the class).
- **Fix:**
  - **473** `instructions.failure_report`: every failure line ends `, newest <ledger_ts of the
    newest row it counts>`; the existing report regexes keep matching.
  - **474** `stm.py`: every temp write takes a per-process name (`.<name>.<pid>.tmp`, as
    `mark_compaction`); fix the class, not the two sites the test plants. The lost update
    (bug-332) is out of scope.
  - **475** one predicate (a prompt whose text starts `<agent-message `, after leading
    whitespace) read where the prompt is read: `scan-prompt` and `memory recall --stdin-json`
    print nothing and log no query for it. Put it where 24.2a's verbs will read the prompt, so
    the mod inherits it.
  - **476** `curator status`: with `CLAUDE_CODE_SESSION_ID` set, print once per session and again
    only when the line changes (state under the store, per session); unset, print as today.
  - **No change to the hook generator or `.claude/settings.json`**: the generated commands stay
    as they are, so nothing changes in live hooks before the deploy.
- **Run:** the lead's tests and the tests of every file you touch, once, at your committed sha,
  on a lane (`scripts/lane-mini.sh` or `lane-local.sh`); tallies from the log.
- **Artifact:** branch commits; `workflow/implementation_summaries/fix-hooknoise.md` (what
  changed, tests with E lines, the self-audit answers). Report as text.
- **Hard rules:** read-only against every live store (`scripts/rmx-master`, read MCP tools); no
  filesystem search from `/`; daemon tests under a short `mkdtemp()` root. red-242a (24.2a) is
  writing tests for the scan, recall and focus verbs on its own clone: keep your change small
  and local, so its GREEN rebases cleanly.
- **Orient first:** a memory recall on hook injection and STM capture; context lookups on
  `instructions.py`, `stm.py`, `cli/scan_cmds.py`, `cli/memory_cmds.py`, `cli/hub_cmds.py`;
  a registry search on the family; name what you found.
- **Time box:** 90 active minutes; report when done or blocked.

limits: tool_calls=300 commits=20 lane_runs=6 active_min=90

## Amendments {#amendments}
