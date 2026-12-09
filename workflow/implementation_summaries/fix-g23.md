---
gmd: "0.1"
id: impl-fix-g23
title: "fix-g23: bug-371 (the 21.5 measurement lines bsd-m3 names) and bug-599 (a fresh session's missing transcript read as a nudge failure)"
tags: [implementation-summary, bug-fix, handoff, nudge, measurement, 0.94.0]
metadata:
  node_type: implementation-summary
  status: complete
  kind: bug fix
  created: 2026-12-08
---

# fix-g23 {#root}

rel: implements -> [[agent-brief-fix-g23]]

kind: bug fix

Release 0.94.0's G23 and G14's one row that does not wait for CF2: two bug fixes, one agent, no
red run (L413-L415); the registry symptoms are the evidence. Branch `fix-g23` from master
`bb93a3bc`; bug-599 `4b5b851c`, bug-371 `e9de4112`. Registry rows keep status `open` for the
lead at the merge. {#lead}

## Withdrawal check {#withdraw}

Neither row could be withdrawn (`.claude/rules/bug-registry.md`): bug-599 is seen twice and puts
a false failure row in `hook_failures.jsonl` on every fresh session; bug-371 is misleading
documentation, which a release pass holds as unfixed (`bsd-pass` `#docs`). {#withdraw-body}

## Orient {#orient}

- Memory recall ("handoff nudge transcript_usage missing transcript hook failure"): nothing on
  the nudge's first-prompt case (top hits: the transcript archive, the subagent hook-ask stall).
- Context `transcript_usage`: defined in `src/refmatrix/handoff.py`, one caller (`nudge`), no
  other reader; the bash fast path in `hooks._nudge_cmd` reads `.point` itself.
- Registry, mechanism "missing file read as a failure on the first event": no earlier row; the
  family is `other`. {#orient-body}

## bug-599 {#bug-599}

- `transcript_usage` adds `missing: True` when the transcript does not exist
  (`FileNotFoundError`); its state stays `unreadable`.
- `nudge` returns `(None, None)` for a missing transcript while the session's `.point` marker
  does not exist: no read has happened, so there are no rows yet, not a failure. Missing after a
  read (the marker exists) stays one counted `nudge` row.
- The census: `transcript_usage` has one caller; the generated bash fast path already sends a
  session with no `.point` to Python and a `.point` session with an unreadable transcript to
  Python, so the generated hook config is unchanged (no regeneration). The prose saying "a
  missing transcript is a counted row" is in `docs/INTEGRATION.md` and the `handoff nudge`
  docstring; both now say the rule. `workflow/plans/task-1k-compaction-save-state.md` keeps its
  spec-time wording (a historical spec).
- Test: AC-6's `missing` case pinned the bug (a missing transcript with no `.point` gave one
  row). It moved into one parametrized test beside AC-6,
  `tests/test_compaction_handoff.py::test_nudge_missing_transcript_is_a_failure_only_after_the_first_read`
  (`before-first-read`, `after-a-read`), through the generated UserPromptSubmit hook command. AC-6
  keeps `agent_id` and `garbage`. {#bug-599-body}

## bug-371 {#bug-371}

Each line [[bsd-m3-g32-confirm-0d49675c]] names in m3-S3 and m3-M1 to m3-M7 is struck or
corrected where it stands, with a dated note naming bsd-m3 and the finding's anchor: the
relation-gaps title, `#combos`, `#shortlist` (both items), `#gmd-gap`, and the 5,431 unit
(m3-M5); term-clique `#verdict`'s three placebo reasons, `#not-signal` item 2 (void), and ~4x
(m3-M4: 4.3x / 6.75x); usage-weight `#verdict` "trustworthy", "mostly cancelled" (m3-M1: not
measured) and the 0.35 precision's scope (m3-M7); r12-pilot's repeated phrase (m3-M2), 84 data
rows (m3-M3) and "all of the main-loop signal" (m3-M6), and the same in task-21.5 row 15 rev 4.
No verdict changed: each rests on the stratified control comparison. m3-S2 ("bug-216
(suspected)", the phase-2 rerun) is its own open finding and is not touched. No test (docs).
{#bug-371-body}

## Tests {#tests}

The brief's one test file, at the committed head, with the repo guards (L609): see the report's
tally line and log `fix-g23-final`. {#tests-body}

## Self-audit {#self-audit}

```
SA-1 real:     handoff.nudge(<mkdtemp root>, envelope with a transcript_path that does not exist)
               -> before first read: (None, None)
               -> after a .point is written: (None, 'nudge: no context usage read: the transcript
                  .../not-yet.jsonl could not be read (FileNotFoundError: No such file or directory)')
               and the lane run of the hook-entry test (log fix-g23-final).
SA-10 power:   N/A: a bug fix has no red run (L413-L415); the registry symptom (two fresh
               sessions' rows, 8ff1cca5 and 14886357) is the evidence, and the replaced AC-6
               `missing` case asserted the buggy row.
SA-8 handoff:  bug-371's guard stays prose-only: nothing checks that every anchor a correction
               voids is marked (its root cause); a lint for it would be a guard task, not taken
               here. m3-S2 stays the lead's open finding.
```

{#self-audit-body}
