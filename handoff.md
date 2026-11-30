---
gmd: "0.1"
id: handoff
title: "Session Handoff for refmatrix"
tags: [handoff, session]
metadata:
  node_type: handoff
---

# Session Handoff for refmatrix {#root}

Date: 2026-11-30, saved 02:4x PST (session 32c160d3). **Release 0.90.0 is cut (`e01aaa82`) and
its gate is running** (full-0900 on `rmxtest7`, bsd-0900). H1.c3, 29.5, the bsd-pass text (1d)
and the I1.g early look are in flight on their own agents. The previous handoff is archived as
[[handoff-028-9080ba4d-0891-window1]].

rel: supersedes -> [[handoff-028-9080ba4d-0891-window1]]
rel: depends-on -> [[plan-of-plans#queue]]
rel: depends-on -> [[orchestration]]

## Active goal {#active-goal}

**`/goal finish the required work to get to the beginning of the mod work`** (set 2026-11-30T07:53Z,
this session). Restore by re-issuing `/goal finish the required work to get to the beginning of the
mod work`. {#active-goal-body}

**Scope (L355):** the queue at the top of [[plan-of-plans#queue]]: 1 window 1 in ask mode (done);
2 H1.c2 (merged), then H1.c3; 3 I1.g's GREEN, then window 2 in ask mode; 4 29.5 lean (the
`cli.py` package move; 4b, the agent definitions, merged); 5 row 16, the plan-24 revision
(approved, L365); 6 mod start. Riders: 1b bug-398 (merged), 1c the launch ledger (merged), 1d
bsd-pass text (in flight), 1e 26.7 pulled ahead (L372, after fix-0900 merges), R release 0.90.x. Everything else is post-mod. {#scope}

**Done when** items 1-5 are merged, released and installed, and row 16's revision is approved
(it is). {#done-when}

**How work runs (L355-L358, L362, L363, L369, L370; ORCHESTRATION `#task-one-path`):** one
`ch-builder` per task writes the test and the change, the test seen failing first; the lead reads
the diff; merge. ch-bsd once per release and once on a critical-path task's code; a critical-path
task also gets an **early ch-bsd look at its spec + test-first commit, task scope only** (L369),
whose findings become ACs. One builder owns each code area per release (L370: composition = the
H1.c builder; I1.g's area = the I1.g builder). WIP ≤ 3 rows besides release work. {#how}

**Position.**
- **Release 0.90.0** (`e01aaa82`, major: 1b, 1c, H1.c2, 4b, bug-399, bug-401): **bsd-0900
  NO-GO, 3B/3S/3M** ([[bsd-0900-r1-e01aaa82]], persisted `101dd479`). Fixes in flight: fix-0900
  (`ch-builder`, `/Volumes/littlebig/refmatrix-fix-0900`: B1 bug-403, B3 bug-404, S1 bug-405, S3
  text, M1, M3) and fix-0900-b2 (build-h1c3, the composition owner, L370:
  `/Volumes/littlebig/refmatrix-fix-0900-b2`, B2 bug-406 + bug-400). Then bsd-0900 runs the one
  confirm by probe (it stands by), the lead merges both and 1d, cuts **0.90.1** (minor; the verify
  set on merged master; full-0900 stays the major's suite). S2: Q143 = a (L372), POP row 1e builds 26.7 before the mod. bug-407 (the
  tdd dispatch gate still teaches RED/GREEN here) is H1.c3's area.
  On GO (no open BULLSHIT; full-0900's failures equal full-0890's by E line): deploy by
  the `release-deploy` skill `#checklist-deploy`, fleet `install-hooks`, the live check, then
  the dev-tree reingest (L371: `rmx reingest --force`, after backing up `catalog.read.duckdb`,
  `facts.log`, `active`; announce it first). 1c's launch ledger goes live at this deploy.
- **Row 1d** (fix-bsdpass-l369): built, head `1ad109a4` (test first `697bce4d`, change
  `f20e9cc6`, summary); its two lane runs `bsdpass-l369-first` and `bsdpass-l369-green` were
  running at save time and their logs not yet copied. Read them, read the diff, merge.
- **Row 2, H1.c3** (build-h1c3): tests first, then it **stops** and reports the test-first sha;
  the lead dispatches the early ch-bsd look (L369) on the H1.c spec `#c3` + those tests and
  sends its findings back as ACs; then it builds. bug-400 folded in. Must not edit `cli.py`.
- **Row 3, I1.g** (bsd-i1g-early): the early look at RED `d1d33de8` is running; its findings
  become ACs in the I1.g GREEN brief. GREEN starts after H1.c3 merges.
- **Row 4, 29.5** (build-295): R0 inventories, tool, guards; its full suite at the base waits for
  slot 7 until full-0900 ends (~03:55 PST). The `cli.py` window is held: no other branch edits
  `cli.py`. D23's store step is the lead's at the merge.
- **Row 1e** (L372): 26.7 (superseded memories get no index line; tiered fold, feedback last)
  starts when fix-0900 merges; early ch-bsd look on its test-first commit.
- **No user decision is pending.** {#position}

**Agents at save time** (in-process teammates; a restart ends them; re-dispatch each from its
brief, whose `#dispatch` holds its ids):

| agent | type | work | clone / branch | base | expected artifact | brief |
|---|---|---|---|---|---|---|
| full-0900 | ch-runner | 0.90.0 full suite, E lines vs full-0890 | dev tree, slot `rmxtest7` | `e01aaa82` | `workflow/review-output/full-0900.log` (this tree) + text report | `workflow/agents/full-0900.md` |
| bsd-0900 | ch-bsd | reported NO-GO; stands by for the one confirm by probe on the fix heads | `/Volumes/littlebig/refmatrix-bsd-0900` / `bsd-0900` | `e01aaa82` | confirm verdict as text | `workflow/agents/bsd-0900.md` |
| fix-0900 | ch-builder | 0.90.0's NO-GO fixes B1, B3, S1, S3, M1, M3 | `/Volumes/littlebig/refmatrix-fix-0900` / `fix-0900` | `4cb2d13a` | branch head + `implementation_summaries/fix-0900.md` + text report | `workflow/agents/fix-0900.md` |
| build-h1c3 | ch-builder | H1.c3 practice packs, AC-16..22; plus B2 + bug-400 on fix-0900-b2 (amendment 1) | `/Volumes/littlebig/refmatrix-h1c3` / `task-H1.c3-practice` (test-first `cdd387e9`); `/Volumes/littlebig/refmatrix-fix-0900-b2` / `fix-0900-b2` (`4cb2d13a`) | `a91039ba` | step-3 E lines; fix-0900-b2 head; then H1.c3 head + summary | `workflow/agents/build-h1c3.md` |
| build-295 | ch-builder | 29.5 `cli.py` → `cli/` package | `/Volumes/littlebig/refmatrix-295` / `task-29.5-cli-package` | `a91039ba` | branch head + summary + two full-suite tallies | `workflow/agents/build-295.md` |
| fix-bsdpass-l369 | ch-builder | bsd-pass 2.1.0 (L369, L370) | `/Volumes/littlebig/refmatrix-bsdpass-l369` / `fix-bsdpass-l369` | `a91039ba` | head `1ad109a4`; report after its two lane logs | `workflow/agents/fix-bsdpass-l369.md` |
| bsd-i1g-early | ch-bsd | early look at I1.g spec + RED | `/Volumes/littlebig/refmatrix-bsd-i1g-early` / `bsd-i1g-early` | `d1d33de8` | text report: findings as ACs, stale tests on merge | `workflow/agents/bsd-i1g-early.md` |

Idle and done (merged): fix-398-fixtures, bsd-h1c2, build-agent-ledger, build-h1c2, agent-defs.
No DB or role prefixes. Background: `scripts/utilization.py watch` (task `blscr672h`, 90 min).
{#agents}

## This session {#did}

- bug-398 and its fixtures merged; H1.c2's B3 class fix confirmed and merged (`396c0afd`); the
  subagent launch ledger built and merged (`375d09bb`); agent-defs merged (`154edf70`);
  bug-399's strict xfail (`9880f650`).
- **Release 0.90.0 cut** (`e01aaa82`); gate dispatched (full-0900, bsd-0900).
- **Rulings L368-L371** (Q127, Q128, Q129, Q142): the replay as a table test at window 1's first
  over-block batch; the early ch-bsd look (L369); one builder per code area (L370); the dev-tree
  reingest at 0.90.0's deploy (L371).
- Dispatched build-h1c3, build-295, fix-bsdpass-l369, bsd-i1g-early.

## Open {#open}

- **Not pushed:** master is ~1,140 commits ahead of `origin/main` (the user pushes).
- A log monitor over the clones must baseline the logs that already exist at start: the clones'
  committed `review-output/*.log` carry checkout mtimes, so an mtime window floods it (it did).
- OPEN.md: the handed-off SKETCHY rows; 0890-r1-S1 / bug-396 and 0890-r1-S4 / bug-390 before
  window 1's day 7 (2026-12-07).

## Resume {#resume}

1. Read the compaction handoff file if one is named; `/recall-state`; this file;
   [[plan-of-plans#queue]].
2. `ListAgents`; for each `#agents` row not alive, check its clone and logs against its brief and
   re-dispatch from the brief file.
3. Read full-0900's log after ~04:00 PST and bsd-0900's report; then `#position`'s steps.

{#resume-body}
