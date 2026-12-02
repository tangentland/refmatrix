---
gmd: "0.1"
id: red-0904fix-notes
title: "red-0904fix RED notes: the 0.90.4 fix round's tests (0904-B1, 0904-B2, S1, S3) and their E lines"
tags: [implementation-summary, red, release, 0.90.4, curator, switch, scan-prompt]
metadata:
  node_type: implementation-summary
  status: red-complete
  created: 2026-12-01
---

# red-0904fix RED notes {#root}

The brief (`workflow/agents/red-0904fix.md`, id `agent-brief-red-0904fix`) and the report
(`workflow/bullshit/2026-12-01-1419-bsd-0904-4eccd37d.md`, id `bsd-0904-4eccd37d`, anchors `#b1`,
`#b2`, `#s1`, `#s3`) are on master, not on `rel-0904`, so they are cited by path here: a wikilink
would dangle on this branch. {#sources}

red-0904fix (`ch-builder`, RED, L426) wrote the tests for the 0.90.4 fix round. No `src/` code
changed on `red-0904fix`. Every test is in `tests/test_scan_prompt_dedup.py` (extended, no new
file). Branch `red-0904fix`, RED commit `3345bcbb`, base `4eccd37d`. GREEN makes them pass and
never changes them. {#lead}

## Orient {#orient}

- **Memory recall** ("curator status drain hook stderr discarded"): only
  `feedback_no_silent_failures` (no `2>/dev/null` on memory hooks); nothing on the curator dedupe.
- **Context lookups:** `cli/hub_cmds.py` `curator_status` and `_curator_line_already_said` (keys on
  `CLAUDE_CODE_SESSION_ID` alone, applies with `--drain`); `cli/scan_cmds.py` gate (report on stderr
  only); `hooks.py` UserPromptSubmit `scan_cmd` (`2>/dev/null || true ; rmx curator status`);
  `switches.py` / `learn_switch.first_marker`; `stm.is_agent_message` (`<agent-message ` only).
- **Registry:** bug-157 (the hook drained what it never showed; fixed `cae4373`): B1 is its
  recurrence. bug-080 (an unreadable `learn.off` read as absent; the hook copies report to
  `~/.refmatrix/learn-switch.log`): the precedent for B2's report file. bug-256 / bug-268 (scan hook
  failures hidden by the stderr redirect): B2's family.

## Tests and E lines {#tests}

Lane `red-0904fix-red1` (mini, slot rmxtest1, sha `3345bcbb`): **8 failed, 34 passed**. Each new
case failed on its own assertion; every control passed. {#tally}

| test (full node id) | finding | at `3345bcbb` | E line |
|---|---|---|---|
| `tests/test_scan_prompt_dedup.py::test_an_agent_message_prompt_gets_no_injected_context[scan-prompt-task-notification]` | S1 | FAILED | `AssertionError: bug-475/0904-S1: scan-prompt searched (1 query row(s)) or injected context for a <task-notification> prompt: ...` |
| `tests/test_scan_prompt_dedup.py::test_an_agent_message_prompt_gets_no_injected_context[scan-prompt-cross-session-message]` | S1 | FAILED | `AssertionError: bug-475/0904-S1: scan-prompt searched (1 query row(s)) or injected context for a <cross-session-message> prompt: ...` |
| `tests/test_scan_prompt_dedup.py::test_an_agent_message_prompt_gets_no_injected_context[memory recall-task-notification]` | S1 | FAILED | `AssertionError: bug-475/0904-S1: memory recall searched (1 query row(s)) or injected context for a <task-notification> prompt: ...` |
| `tests/test_scan_prompt_dedup.py::test_an_agent_message_prompt_gets_no_injected_context[memory recall-cross-session-message]` | S1 | FAILED | `AssertionError: bug-475/0904-S1: memory recall searched (1 query row(s)) or injected context for a <cross-session-message> prompt: ...` |
| `tests/test_scan_prompt_dedup.py::test_an_agent_message_prompt_gets_no_injected_context[scan-prompt-agent-message]` | S1 control | passed | - |
| `tests/test_scan_prompt_dedup.py::test_an_agent_message_prompt_gets_no_injected_context[memory recall-agent-message]` | S1 control | passed | - |
| `tests/test_scan_prompt_dedup.py::test_the_curator_line_is_said_once_per_change_per_session` | B1 control (now the hook form) | passed | - |
| `tests/test_scan_prompt_dedup.py::test_an_explicit_in_session_curator_status_always_prints` | B1 | FAILED | `` AssertionError: 0904-B1: an explicit in-session `rmx curator status` (call 1, after the hook said the line) printed '' `` |
| `tests/test_scan_prompt_dedup.py::test_an_in_session_curator_drain_prints_every_entry_it_drains[agent]` | B1 | FAILED | `` AssertionError: 0904-B1: `status --drain` (agent) drained 3 entr(ies), printed none of ['b904_drain_0.md', 'b904_drain_1.md', 'b904_drain_2.md']: stdout '' `` |
| `tests/test_scan_prompt_dedup.py::test_an_in_session_curator_drain_prints_every_entry_it_drains[hook]` | B1 | FAILED | `` AssertionError: 0904-B1: `status --drain` (hook) drained 3 entr(ies), printed none of ['b904_drain_0.md', 'b904_drain_1.md', 'b904_drain_2.md']: stdout '' `` |
| `tests/test_scan_prompt_dedup.py::test_an_unreadable_switch_marker_is_reported_where_the_hook_keeps_it` | B2 | FAILED | `AssertionError: 0904-B2: the hook's unreadable-marker report reached no surface it keeps: <tmp>/rmxhome/switches/hook-reports.log holds []` |
| `tests/test_scan_prompt_dedup.py::test_the_scan_prompt_switch_pauses_only_the_hook_entry[store]` | S3 pin | passed at base; FAILED on the mutant | `AssertionError: 0904-S3: a paused hook call wrote {'query.log': 3, 'recall-events': 100, 'capture': 3} -> {'query.log': 4, 'recall-events': 133, 'capture': 4}` |
| `tests/test_scan_prompt_dedup.py::test_the_scan_prompt_switch_pauses_only_the_hook_entry[global]` | S3 pin | passed at base; FAILED on the mutant | `AssertionError: 0904-S3: a paused hook call wrote {'query.log': 7, 'recall-events': 281, 'capture': 7} -> {'query.log': 8, 'recall-events': 314, 'capture': 8}` |

{#table}

**S3 holds at base** (bsd-0904 said so, probe p3), so its asserts cannot fail at `3345bcbb`. To
see them fire, a mutant moved the gate below the writes: branch `red-0904fix-s3-mutant`, commit
`de1ec9fd` (never merged; `scan_cmds.py` computes and logs the scan, then skips only the echo when
paused). Lane `red-0904fix-s3mutant` (mini, slot rmxtest2): 2 failed, both on the S3 assert
above. The same test's control asserts that an unpaused call moves all three counters. {#s3-mutant}

## What each test pins {#pins}

- **B1.** The hook form is the GENERATED UserPromptSubmit entry, `HOOK_ENV` included, with its
  scan-prompt segment cut (`_curator_hook_cmd`; the per-test store has no daemon), run with
  `CLAUDE_CODE_SESSION_ID` set. The old bug-476 test called `rmx curator status` explicitly and
  asserted it was silent the second time, which is the defect; it now runs the hook form and
  keeps its sequence. The explicit call is an agent's (`CLAUDECODE=1`, same session): it prints
  every time after the hook said the line. `--drain` runs as an agent and under
  `RMX_INVOCATION_SOURCE=hook` (L426: never suppressed with `--drain`): every drained entry is
  printed, all 3 are printed and the spool is empty after. {#b1}
- **B2.** Switch off at store scope, `chmod 000 <store>/switches` (restored in a `finally` to its
  recorded mode, then the switch is turned on in an outer `finally`), the full generated
  scan-prompt entry with its `2>/dev/null` (the test asserts the redirect is in the command). The
  entry still injects (the unreadable marker reads as absent). A line naming `scan-prompt` and
  `UNREADABLE` must be in `<RMX_HOME>/switches/hook-reports.log`. Then, with the marker readable
  again (so the live walk has no error to print), `rmx switch scan-prompt` status must say OFF and
  print `UNREADABLE`, which only the kept report can supply. {#b2}
- **S1.** The three wrappers are `<agent-message from="...">`, `<task-notification>` (with
  `<task-id>`, `<status>`, `<summary>`, `<result>` children) and
  `<cross-session-message from="...">`, crossed with both entries (scan-prompt, memory recall).
  The user's own text is the control in every case. {#s1}
- **S3.** `_hook_writes(root)` counts query.log lines, `recall-events.jsonl` lines and the
  injection-capture records. The paused call leaves all three unchanged. {#s3}

## For GREEN {#for-green}

- **B2's twin on master.** L426 ports the fix to master, where the gate lives in
  `verbs.scan_prompt` and has the same stderr-only report. That port needs the same surface. This
  test is written against `rel-0904`'s `cli/scan_cmds.py` path, and it carries to master unchanged
  because it goes through the generated entry.
- **B2's status line** is read after the chmod is restored. A status that prints only the live
  marker error passes nothing: it has to read the hook's report.
- **The hook form of B1** is found by cutting the scan-prompt segment out of the generated
  command (` ; `-split after the first `rmx `). If GREEN changes the curator segment (for example
  a `--hook` flag), the test follows it. If GREEN moves the curator segment into a separate entry,
  `_curator_hook_cmd`'s assert names that.
- **S2** (the two false comments) is GREEN's and has no test.
- **CLASS-FIX 0904-CF1** (one recording helper for the scan/recall hook stderr) is the next
  release's, not this round's. {#for-green-list}

## Self-audit {#self-audit}

```
SA-1 real:     scripts/lane-mini.sh ... 3345bcbb red-0904fix-red1 tests/test_scan_prompt_dedup.py
               -> "8 failed, 34 passed in 54.81s" (every test goes through the generated entry or rmx CLI)
SA-10 power:   each FAILED row above, at 3345bcbb, with its E line; S3 at de1ec9fd (mutant):
               "0904-S3: a paused hook call wrote {...} -> {...}" ([store], [global])
SA-8 handoff:  none. S2 and the master port (verbs.scan_prompt) are named in L426 for GREEN;
               CF1 is an OPEN.md CLASS-FIX row
```

{#self-audit-body}
