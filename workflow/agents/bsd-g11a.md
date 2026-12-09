---
gmd: "0.1"
id: agent-brief-bsd-g11a
title: "Brief: bsd-g11a (ch-bsd, G11a's shared-code pass): seen-failing and fixed-is-reachable"
tags: [agent-brief, bsd, 0.94.0, g11a]
metadata:
  node_type: brief
  created: 2026-12-08
---

# bsd-g11a: G11a's shared-code pass {#root}

rel: implements -> [[plan-of-plans#queue]]

You are bsd-g11a, `ch-bsd`. **Kind of work:** the pass over a merge-ready fix group that changes
shared code (`checks.py`, the commit and merge checks every commit runs; L559) and closes an open
BULLSHIT (0902-r1-B1 = bug-454), read-only against every live store. Named teammates get no
preloaded skills (bug-642): read `.claude/skills/bsd-pass/SKILL.md` (your procedure), `self-audit`
and `ch-bsd-local` first. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-bsd-g11a`, branch `bsd-g11a` at green-g11a's head
  `92b08e4b`. `scripts/lane-mini.sh` first, else `lane-local.sh`; never slot 7.
- **Range:** `git diff 6e4de1d6 92b08e4b` (green-g11a merged master `6e4de1d6` last): RED's cases
  (red-g11a `5bf64711`) and GREEN's fix in `src/refmatrix/checks.py`, the `seen-failing` unit text
  1.4.1, its VERSIONS row and `.claude/rmx-instructions.json`.
- **Read:** `workflow/bug_registry.md` bug-454, bug-469, bug-685, bug-700, bug-702; the finding
  `workflow/bullshit/2026-11-30-1745-bsd-0902-c4e81660.md` `#b1`; red-g11a's and green-g11a's
  summaries (the guards, the mutation table m1-m8, the real-history checks).
- **Check against:** CLAUDE.md `#test-discipline` (rules 5, 7), the impressions and PATTERN files
  (`2026-09-15-PATTERN-guard-cannot-fire`), the registry's `recurring` rows in Family
  `docs-process` and `generated-config`.
- **Questions to answer with evidence:**
  1. 0902-r1-B1: can a row naming a test beside an AC id or a description still pass
     `seen-failing`? Plant the finding's forms and their neighbours (a test id in a table whose
     error cell is a sentence, a node id in prose followed by an AC).
  2. bug-469: does a merge in either direction judge exactly the rows the branch wrote (an
     agent's merge of `origin/master` with a stale local `master`; the lead's merge of a branch
     with a bad `fixed <sha>` row; an octopus or a merge of a merge)?
  3. bug-685, bug-700, bug-702: can a changed old summary still exempt a merge's new tests, or stop
     it on an old line? Is the new `_SURVIVE_RE` too narrow (a real survivor record written
     `survived:` or after a `-` bullet still read)?
  4. Real history: replay the checks over the last 20 merges on master with the branch's code;
     name every verdict that changes and why.
  5. The deployed gap: these checks run from the deployed rmx; what does 0.94.0's deploy change
     for agents mid-flight (a clone on an old base)?
- **Artifact:** your report under `workflow/bullshit/` as the skill says, committed on your branch;
  a summary by SendMessage with each finding's level. BULLSHIT and GATE hold the merge; SKETCHY and
  MEH become bug rows (ids from the lead; the next free is bug-708).
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never export
  `REFMATRIX_ROOT`; probes in throwaway repos under a short `mkdtemp()` root or a copy.
  Token-conservative: tallies on screen, full logs to files, targeted reads, memory recall at
  `--k 5`, no subagents, the report written once. Poll anything you run in the background inside
  your turn (bug-487).
- **Orient first:** a memory recall on seen-failing and fixed-is-reachable; your impressions on
  guards that cannot fire; name what you found.
- **Ask (L562)** where your sources are silent or disagree. **Time box:** as the limits say. Near
  a limit, ask the lead with what is done, what is left, the amount and why.

limits: tool_calls=300 commits=6 lane_runs=4 active_min=180

## Amendments {#amendments}
- **A1 (2026-12-08, the lead; clone-only, L610): pass 2 (the confirm) of G11a's round.** Fetch
  green-g11a's head `9b8048fb` (`/Volumes/littlebig/refmatrix-green-g11a`, branch `green-g11a`)
  and merge it into `bsd-g11a`. Per bsd-pass `#confirm`: check g11a-B1 and g11a-B2's fixes
  (`a3f9edca`, `e9b6bc81`, `22400fb0`) and the code each touched, by probe; whether
  0902-r1-B1 now closes (its six description-cell plants and the AC-id forms); S1 and S2. Read
  green-g11a's summary `#a2` (the replay table, the 9 mutants): in particular the four new
  35.4 stops it names (bug-691..693's tests named beside a description only) and the widened
  `renamed`/`xfail` rule. Append `#confirm` to your report, its INDEX and last_run lines; any
  new MEH stays in the report (L610). Report once, in your final message, with each finding's
  level and the closing evidence (sha per OPEN row).

limits: tool_calls=500 commits=40 lane_runs=40 active_min=300
