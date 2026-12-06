---
gmd: "0.1"
id: agent-brief-green-246
title: "Brief: green-246 (ch-builder, Sonnet): 24.6's GREEN, context and observation in the mod (make red-246's 53 REDs pass)"
tags: [agent-brief, green, plan-24, mod]
metadata:
  node_type: brief
  created: 2026-12-06
---

# green-246: GREEN for 24.6 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-246, `ch-builder` in the **GREEN** role for a **feature** (24.6, context and
observation; L476, L497): make red-246's tests pass. **Never change a test RED wrote**
(`mod/tests/{context,observe,stop,rules,standdown}.test.ts`, its additions to
`mod/tests/support.ts` and to the `tests/` files its notes list). A test you think is wrong goes
to the lead with its E line and the requirement; go on with the rest. Your summary declares
`kind: feature GREEN`. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-246`, branch `green-246`: red-246's tests
  (`caf0cab1`) with master merged; the dispatch names the sha. Lane group B, at most 2 runs at a
  time, never slot 7.
- **Read:** the spec `workflow/plans/plan-24-mod-transport-tasks/task-24.6-context-and-observation.md`
  whole, above all `#rev-2026-12-05`, `#rev-answers` (L497: q3 the overflow line outside the byte
  budget under its own cap; q8 the call log kept like the session archive) and **`#red-rulings`
  (C1-C13: the lead's rulings on RED's issues; they govern where the spec was open: C2 drops
  AC-13's code leg, C5 `refused`, C6 `OVERFLOW_LINE_BYTES` = 512, C7 the P-render tests are
  yours to move to S)**; RED's notes `workflow/implementation_summaries/task-24.6-red-notes.md`
  (`#tests`, `#guards`, `#issues`); 24.5's summary `task-24.5-mod-core.md`; `mod/` as it stands;
  `eval/mod_probe/batch5/batch5-results.md` (`context` is a string array).
- **Build:** what the spec's `#files` names in `mod/src/` and `src/` (R1-R12 as revised), to the
  forms RED pinned. **C7:** the existing tests that pin the old P render move to S; each changed
  assertion is listed in your summary, old line and new. **C4:** add the `focus call-text` row to
  `tests/test_verb_parity.py`'s seeds. Nothing else.
- **Not yours:** AC-7 and AC-9 (the lead's probes); bug-558 and bug-559.
- **Run:** RED's files and the tests of every file you touch, at your committed sha, on the local
  lane (`scripts/lane-local.sh`), in the foreground (Bash timeout 600000), never
  `run_in_background`. The TS tests run through `tests/test_mod_gates.py`, and their per-test
  lines with `claude plugin test mod` on a `git archive` of the committed sha in the scratchpad
  (bug-559). No test run on an uncommitted tree. Re-run only what a change touched. Tallies from
  the log's verdict line; failures compared by E line.
- **Artifact:** branch commits; `workflow/implementation_summaries/task-24.6-context-and-observation.md`
  (what changed, each AC with its test and tally, C7's list, the self-audit answers, `#open`).
  Report as text.
- **Hard rules:** read-only against every live store; probes never against this repo's live store
  or settings; no filesystem search from `/`; never export `REFMATRIX_ROOT`; no network installs;
  caller lists from `rg -n` (bug-526); commit any edit before switching branches.
- **Orient first:** a memory recall on 24.6, injection, the relational form and the STM ring;
  context lookups on `scan.py` `scan_prompt`, `stm_capture.py`, `hooks.py`, `mod/src/`; a
  registry search on the `retrieval-ranking` and `generated-config` families; name what you
  found.
- **Time box:** 240 active minutes; report when done or blocked.

limits: tool_calls=500 commits=30 lane_runs=8 active_min=240

## Amendments {#amendments}

**A1 (the lead, 2026-12-06), rulings on the summary's `#open`; build these, then run the
touched tests once at your committed sha:**

1. **#41** is the lead's: RED's test is edited on branch `lead-246` (a per-row span check).
   Do nothing to it.
2. **The budget (open 2):** the scan's content budget is derived, never typed: the prompt
   command's budget minus `OVERFLOW_LINE_BYTES` minus the curator line's cap (9,500 − 512 −
   500 = 8,488 B today), one expression the `hook_budget` table reads, so content + overflow
   line + curator never exceed the command budget. A test pins the sum through the entry point.
3. **`--max-tokens` (open 3):** q3 holds: drop `--max-tokens 2000` from the generated scan
   command and `max_tokens` from `HOOK_ARGS`; regenerate (`modgen`, the TS `hookargs`). The CLI
   keeps accepting `--max-tokens` as a no-op, since installed hooks in other repos pass it until
   their install window.
4. **The curator line (open 4):** move bug-476's once-per-change suppression from the CLI into
   the verb (`rmx_curator` status decides), so the shell hook and the mod print the line once
   per change. A test through the mod's request and one through the shell command.
5. **The legend after a hold-out (open 6):** rebuild the legend from the kept rows, so a rate-1
   payload is one rate 0 could produce (L298 (2)). A test through the scan entry point.
6. **Encoded ids (open 7):** check that `rmx context <percent-encoded id>` resolves; if not,
   decode in the resolver. A test.
7. Open 5 is accepted as written; open 8 is the lead's at the install window.

limits: tool_calls=650 commits=40 lane_runs=12 active_min=330

**A2 (the lead, 2026-12-06), found by the lead's AC-9 run (bug-562):** on a project whose
`.claude/settings.json` already holds rmx hooks (an uncomposed project, as `rmx init` leaves
one), `rmx install-hooks --apply --mod-guard prompt,tool,stop,rules` prints `skip
.claude/settings.json (already has rmx hooks; pass --force to replace)` yet records
`flags.mod_guard`. The mod then works every listed class while the unguarded shell entries
also run: the AC-9 run wrote `input`, `say` and `Agent` twice (once per transport). Fix: the
flag and the guarded entries land together or not at all: when the settings write is skipped,
`--mod-guard` records nothing, prints why, and exits non-zero naming `--force`. A test through
`rmx install-hooks` on a project that already has rmx hooks (no flag recorded, the exit code,
the line), beside RED's AC-6 tests (do not change those).

**A3 (the lead, 2026-12-06), on the A1 report's `#open` 3 and 4; after A2:**

1. **The overflow line must run as printed (open 3).** Keep its form (`+N more: rmx context
   <id> <id> …`, L497 q3) and make `rmx context` take one or more symbols: each is built and
   printed in turn as one symbol is today; one symbol behaves exactly as now. The MCP verb is
   unchanged. A test runs the overflow line a real scan printed, as printed, and gets each id's
   context (exit 0).
2. **One escape table (open 4).** `_row_id`'s escape and `row_id_decode` read one table, so
   every character escaped decodes back (U+2028 included); a round-trip test over that table.

limits: tool_calls=750 commits=48 lane_runs=14 active_min=360
