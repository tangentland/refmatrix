---
gmd: "0.1"
id: agent-brief-fix-g4
title: "Brief: fix-g4 (ch-builder): row 6b's G4, STM capture quality (bug-103, bug-104, bug-233), fixed at the second sighting (L599)"
tags: [agent-brief, bug-fix, stm, 0.94.0]
metadata:
  node_type: brief
  created: 2026-12-08
---

# fix-g4: STM capture quality {#root}

rel: implements -> [[6b-triage#resort-l599]]

You are fix-g4, `ch-builder`. **Kind of work:** a bug-fix group (three adjacent rows, one code
area, no major finding, no class fix): one agent, no red run (L413-L415); your summary declares
`kind: bug fix`. L599 (the user, 2026-12-08): a bug is fixed at its second sighting, and all
three rows were seen again today. Named teammates get no preloaded skills (bug-642): read
`ch-builder-local` and `self-audit` first. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-fix-g4`, branch `fix-g4` at master `21606cff`.
  `scripts/lane-mini.sh` first, else `lane-local.sh`; never slot 7.
- **Read:** registry rows bug-103, bug-104, bug-233 (`workflow/bug_registry.md`, their
  `#details` entries); `workflow/plans/6b-triage.md` (G4's line and `#resort-l599`);
  `src/refmatrix/stm.py` (`_extract_refs`, `is_junk_ref`), `src/refmatrix/stm_capture.py`
  (the git milestone code, ~:420), the PostToolUse focus hook path; `tests/test_stm*.py`.
- **Today's sightings** (the lead's session 67d35b17, its digest in
  `/Users/tholley/claude_tools/refmatrix/.refmatrix/handoffs/67d35b17-6a68-4198-b5b5-3f92930e19c7.txt`,
  read-only): bug-104, the top concepts were `s.repla`, `s.count`, `collections.Count`,
  `sys.path.inser`, `csv.reade`, `v.split` from the lead's inline scripts; bug-103, the
  lead's milestones hold `commit 0b8b0dc fix(lint): …` (green-350's commit in its gmd clone)
  and bsd-331's `cherry-pick 0904a690`; bug-233, milestones `merge (ref state unreadable:
  RuntimeError)` and `commit (ref state unreadable: RuntimeError)`.
- **Withdraw first:** if a row can plausibly be withdrawn (the bug-registry rule's first
  bullet), say so before fixing it.
- **The tests (you write them, L448: ch-bsd then reviews your changeset before the merge),**
  through the entry point users call (the PostToolUse focus hook with a hook payload, on a
  throwaway STM root under a short `mkdtemp()`), one parametrized test per behaviour, in the
  existing `tests/test_stm*.py` file that owns it:
  1. bug-104: a Bash event whose command is a heredoc or a `python3 -c` script adds no ref
     from the script body (`s.replace`, `collections.Counter`, `sys.path.insert`,
     `re.search`, truncated or whole, never become focus concepts), while a path or symbol on
     the command line outside the script still does.
  2. bug-103: an event from a teammate or a subagent is recorded under that agent, and the
     lead's focus graph and digest do not take it. Find what the payload carries (agent id,
     teammate name) from real payloads in the hook logs, never by guessing; say which field.
  3. bug-233: milestones for `git -C <other repo> commit`, `cd <other repo> && git commit -m
     x`, `pytest …; git checkout -- f`, and a ref read that raises: the diffstat is the
     acted-on repo's or none, the label is git's own line or the subcommand alone, and a failed
     ref read is no milestone: it is counted and printed (STM capture is a memory path, so
     nothing drops silently).
  Run them once at your committed sha with the `tests/test_stm*.py` files you touch (not the
  full suite). Seen failing is not required (a bug fix), but say what each test checks.
- **Artifact:** commits on `fix-g4`; `workflow/implementation_summaries/fix-g4.md`
  (`kind: bug fix`, each row's fix, test and log, SA-1, SA-10, SA-8); the three registry rows'
  Fix and Status cells updated on your branch; a report to the lead by SendMessage.
- **Hard rules:** read-only against every live store (the lead's STM ring, the dev store);
  no filesystem search from `/`; never export `REFMATRIX_ROOT`; lookups through
  `scripts/rmx-master` or the read-only `mcp__rmx__*` tools; tests on a lane at your
  committed sha. CLAUDE.md `#no-silent-failures` holds on STM capture. Token-conservative:
  tallies on screen, full logs to files, targeted reads, memory recall at `--k 5`.
- **Orient first:** a memory recall on STM capture, junk refs and subagent focus; a context
  lookup on `_extract_refs`, `is_junk_ref` and the milestone code; a registry search of
  Family `memory-session` for siblings; name what you found.
- **Ask (L562)** where your sources are silent or disagree. **Time box:** as the limits say;
  near a limit, ask the lead with what is done, what is left, the amount and why.

limits: tool_calls=300 commits=8 lane_runs=4 active_min=150

## Amendments {#amendments}
