---
gmd: "0.1"
id: agent-brief-red-0904fix
title: "Brief: red-0904fix (ch-builder, RED, Sonnet): the 0.90.4 fix round (0904-B1, 0904-B2, S1, S3)"
tags: [agent-brief, red, release, 0.90.4]
metadata:
  node_type: brief
  created: 2026-12-01
---

# red-0904fix: RED for the 0.90.4 fix round {#root}

rel: implements -> [[plan-of-plans#queue]]

You are red-0904fix, `ch-builder` in the **RED** role for major ch-bsd findings (L414/L415, L426):
write the tests, each seen failing at base for the reason it names; a separate GREEN makes them
pass. **You write no `src/` code.** {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-red-0904fix`, branch `red-0904fix`, base
  `4eccd37d` (`rel-0904`: 0.90.3 + fix-hooknoise + the scan-prompt switch). Lane group B, at most 2
  runs at a time, never slot 7.
- **Read:** the report `workflow/bullshit/2026-12-01-1419-bsd-0904-4eccd37d.md` (on master:
  `git -C /Users/tholley/claude_tools/refmatrix show master:<path>`), `#b1`, `#b2`, `#s1`, `#s3`;
  L426 in master's `workflow/ledgers/rulings.md`; the tests at the end of
  `tests/test_scan_prompt_dedup.py` (bug-475, bug-476, the switch).
- **Write** (extend that file; one behaviour per test, variants parametrized):
  1. **B1:** the once-per-session curator line is the HOOK's only: through the generated
     UserPromptSubmit entry (or `RMX_INVOCATION_SOURCE=hook`) with `CLAUDE_CODE_SESSION_ID` set it
     is said once per change; an explicit in-session `rmx curator status` ALWAYS prints the line
     (control); an in-session `rmx curator status --drain` prints every entry it drains and the
     spool keeps what it did not print. Change the existing bug-476 test where it pins the defect
     (its `status()` is an explicit call).
  2. **B2:** switch off at store scope, then `chmod 000 <store>/switches` (restore in a
     `finally`), then the generated scan-prompt entry, redirect included: a line naming the switch
     and UNREADABLE lands in `<rmx home>/switches/hook-reports.log` (rmx home = `RMX_HOME`), and
     `rmx switch scan-prompt` status prints it. The unreadable marker still reads as absent.
  3. **S1:** the bug-475 test's prompt wrappers become three: `<agent-message from="...">`,
     `<task-notification>`, `<cross-session-message from="...">`; the user's own text stays the
     control.
  4. **S3:** the switch test asserts a paused hook call writes nothing: the query.log rows, the
     recall events and the capture records are unchanged across it.
- **Seen failing:** run the file once at your committed sha on a lane; each new case fails for
  its reason (E line); the controls pass.
- **Artifact:** branch commits; `workflow/implementation_summaries/red-0904fix-notes.md`: one row
  per test with its FULL node id and its E line (never `..._` short forms, bug-486). Report as
  text.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; tests under
  a short `mkdtemp()` root; every chmod restored.
- **Orient first:** a memory recall on the curator drain and hook stderr; context lookups on
  `cli/hub_cmds.py`, `switches.py`, `cli/scan_cmds.py`, `stm.py`; a registry search on bug-157,
  bug-080, bug-256; name what you found.
- **Time box:** 90 active minutes; report when done or blocked.

limits: tool_calls=250 commits=15 lane_runs=6 active_min=90

## Amendments {#amendments}
