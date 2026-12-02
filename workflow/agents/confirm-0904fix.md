---
gmd: "0.1"
id: agent-brief-confirm-0904fix
title: "Brief: confirm-0904fix (ch-bsd, confirm pass): 0904-B1 and 0904-B2 after green-0904fix, both branches"
tags: [agent-brief, bsd, confirm, release, 0.90.4]
metadata:
  node_type: brief
  created: 2026-12-01
---

# confirm-0904fix: the confirm pass on 0904-B1 and 0904-B2 {#root}

rel: implements -> [[plan-of-plans#queue]]
rel: depends-on -> [[agent-brief-green-0904fix]]

You are confirm-0904fix, `ch-bsd`, on the **confirm pass** L426 names: B1 and B2 only, after
green-0904fix. Each iteration narrows (`bsd-pass`): you check whether those two are fixed on the
path production runs, and you report anything new only if the fix itself caused it. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-confirm-0904fix`. Branch `green-0904fix` at
  `a9453124` is the release side (base `rel-0904` `4eccd37d`, fix `70018e09`). Branch
  `green-0904fix-master` at `855b11c9` is the master port (`bdc6129a` merges the fix into
  master `e28867c8`). Lane group B, at most 2 runs at a time, never slot 7.
- **Read:** bsd-0904 `#b1` and `#b2`
  (`git show master:workflow/bullshit/2026-12-01-1419-bsd-0904-4eccd37d.md`, using
  `git -C /Users/tholley/claude_tools/refmatrix`); L426; GREEN's summary
  `workflow/implementation_summaries/green-0904fix.md` and its self-audit answers; RED's notes
  `red-0904fix-notes.md`.
- **Check, on BOTH branches:**
  - **B1:** re-run bsd-0904's probe. Under the GENERATED UserPromptSubmit entry with
    `CLAUDE_CODE_SESSION_ID` set, the hook says the line once per change. An explicit in-session
    `rmx curator status` always prints. `--drain` under either invocation prints every entry it
    drains.
  - **B2:** switch off at store scope, `chmod 000 <store>/switches` (restore it), then the
    generated scan-prompt command with its redirect. The report must be kept and shown by
    `rmx switch scan-prompt`. Also probe GREEN's untested rate limit (one line per distinct
    report per hour) through the hook path, across many prompts.
  - **The port:** master's `verbs.scan_prompt` carries B2's report. `cli/scan_cmds.py` on master
    is still master's adapter. Nothing else of `rel-0904` changed master's behaviour.
- **Artifact:** the report as text, which the lead persists. For each of B1 and B2: `fixed` (with
  its sha and the probe that shows it) or `not fixed`. New findings are ranked by level, and each
  BULLSHIT carries `question`, `prior`, `reach` and `class`. GO or NO-GO for 0.90.4.
- **Hard rules:**
  - Read-only against every live store.
  - No filesystem search from `/`.
  - Probes use a throwaway store under a short `mkdtemp()` root with its own `RMX_HOME`.
  - Tests run on a lane at a committed sha, in the FOREGROUND (Bash timeout 600000), never
    background-then-idle (bug-487).
  - Every chmod is restored.
- **Orient first:**
  - A memory recall on the curator drain and the hook stderr surface (the impression
    `impression_bsd_scan_hook_stderr_is_not_a_surface`).
  - Context lookups on `cli/hub_cmds.py`, `switches.py`, `cli/scan_cmds.py` and master's
    `verbs.scan_prompt`.
  - Name what you found.
- **Time box:** 90 active minutes; report when done or blocked.

limits: tool_calls=250 commits=10 lane_runs=4 active_min=90

## Amendments {#amendments}
