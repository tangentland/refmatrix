---
gmd: "0.1"
id: instruction-check-replay
title: "I1.e AC-9: the eleven first checks replayed over 90 days of master"
tags: [measurement, plan-32, i1e, checks, replay]
metadata:
  node_type: measurement
  created: 2026-11-27
  author: green-i1e
---

# I1.e AC-9: the first checks replayed over 90 days of master {#root}

rel: implements -> [[task-I1.e-first-checks#ac-9]]
rel: evidence-for -> [[task-I1.e-first-checks#d6]]

D6: before window 2, each commit check runs over the commits of the last 90 days on `master`
and each merge check over its merges. Every failure is read as a real miss or a check bug.
Window: the 1,278 first-parent commits of `master` from `79d80c86` (2026-09-02) to `7446afae`
(2026-11-27): 993 commits, 216 merges, 69 releases (commits that change the version line).
{#window}

## Method {#method}

- Each commit C is judged by `checks.head_context(repo, C)`: the same function the PostToolUse
  leg uses on HEAD (merge when C has two parents, its files the branch's `P1...P2`; release when
  it changes the version line; else commit, its own files). A merge also runs the commit checks
  over the range, a release the commit checks too (D1).
- Builtins (`pop-in-commit`, `registry-row`, `fixed-is-reachable`, `open-findings`,
  `self-audit-section`, `seen-failing`, `never-red`) run in-process through `checks.run_builtin`
  with the `RMX_CHECK_*` variables the runner sets (`RMX_CHECK_COMMIT` = C, so every file is
  read from C's tree).
- The local scripts run from this branch's `scripts/checks/`. `gmd-lint` and `question-cell`
  run in a worktree checked out at C, so `gmd-lint` ran each commit's own
  `scripts/lint-gmd.sh` (and its own `tools/gmd/lint.py`), with `.venv-eval` linked into the
  worktree because older wrappers require it at the checkout root.
- The first pass shared four worktrees as `index % 4`, which let two workers check out one
  worktree at once; its working-tree results were discarded and both working-tree checks were
  re-run with one worktree per worker (`relint2.py`). Scripts:
  `workflow/measurements/instruction-check-replay/`.

{#method-body}

## Results {#results}

| Check | On | Scanned | Failed | Verdict |
|---|---|---|---|---|
| `gmd-lint` | commit | 1,107 commits with a `.md` in the lint scope | 956 + 8 could not run | real miss (see [[#gmd-lint]]); 8 could not run: the commit predates `scripts/lint-gmd.sh` |
| `pop-in-commit` | commit | 1,278 (216 merges, 69 releases) | 228 (was 271) | 43 cleared by the two fixes (38 commits from before the POP existed, 5 merges that carry the POP in the merge commit); 228 real misses ([[#pop]]) |
| `registry-row` | commit | 1,278 | 21 | real miss: each names a bug whose row the registry at that commit did not hold; all before 2026-11-15 |
| `fixed-is-reachable` | commit | 1,278 | 27 | real miss: 26 rows read `fixed` with no sha (the registry form before R162), 1 names `8a65aa2`, no commit here; all 2026-09-14 to 2026-10-07 |
| `no-local-mcp` | commit | 1,278 | 0 | none |
| `impressions-cap` | commit | 1,278 | 76 | real miss: IMPRESSIONS.md over 50 lines; all 2026-09-16 to 2026-11-24, before the cap (L234, 2026-11-25) |
| `question-cell` | commit | 26 commits carrying OPEN.md or CLOSED.md | 7 could not run | could not run: the 7 commits (2026-11-24, 11-25) predate `scripts/bsd-tally.py`; the script now says so (exit 127); 19 pass |
| `open-findings` | release | 69 releases | 2 | real miss: 0.86.0 (`89e05d4c`) did not name GATE `t05-c2-MB1d`; 0.87.0 (`3d183f1b`) did not name the open i1c rows |
| `self-audit-section` | merge | 216 merges, 119 of them build merges (L314 (a)) | 116 (was 213) | real miss ([[#self-audit]]) |
| `seen-failing` | merge | 216 merges | 149 | real miss under the ruled forms ([[#seen-failing]]) |
| `never-red` | merge | 216 merges | 0 (was 1) | the 1 was a check bug, fixed and re-run ([[#never-red]]) |
| `handoff-ac` | commit | 537 commits since 2026-09-01 that change the registry or OPEN.md (a commit that changes neither changes no row, so it passes by construction) | 66 commits, 119 problems (was 77, 146) | real miss: 115 hand-offs with no AC link (59 rows), 3 a link whose section omits the id (bug-136's rider), 1 a link to a report not yet committed (bug-202); the 27 cleared were check bugs (two phrase forms), fixed and re-run ([[#handoff]]) |

{#results-table}

## Check bugs found and fixed {#fixed}

- **pop-in-commit** ({#pop}): the first version counted the POP "in" a merge only when the
  merged branch changed it, and checked projects that keep no POP. The check now also counts
  a change of `workflow/plan-of-plans.md` between the commit and its first parent, and skips a
  commit at which no POP exists. Re-run: 271 -> 228. Corrected (bsd-i1e r1 S3, L323 (7)): the
  43 cleared are 38 commits from before the POP existed (2026-09-02 to 09-14; the no-POP skip)
  and 5 merges of 2026-11-15 that carry the POP in the merge commit itself (606c0c83,
  662abfa8, 88c29005, a0c75608, e997154d). An earlier text cited 58649a55 as such a merge: it
  is not; neither the merge nor its branch changes the POP, and it still fails. Over the 32
  first-parent merges on master since 2026-11-25 the check fails 31: the lead commits the POP
  after the merge. From window 2 nearly every dev-tree merge stops until the POP row rides in
  the merge commit (L323: merges carry their POP row). The 228 left are real misses: 77 merges
  since 2026-11-15 (the POP is the source of truth from that day) and 110 before it whose
  branch and merge commit leave the POP unchanged, 28 releases (27 before 2026-11-15) and 13
  commits that change a plan's `metadata.status` (12 before 2026-11-15).
- **never-red** ({#never-red}): `bfc34358` (29.4a) added `tests/fixtures/suite_health/
  case_outcomes.py`, a fixture module whose non-strict xfails are data for the suite-health
  tool. The check now reads only files pytest collects (`test_*.py`, `*_test.py`,
  `conftest.py`). Re-run: 1 -> 0.
- **question-cell**: a commit with no `scripts/bsd-tally.py` exited 2 (python's "can't open
  file"), which the runner would have shown as `fail`; it now exits 127, `could not run`,
  named.

{#fixed-body}

## Reading the real misses {#reading}

- **gmd-lint** ({#gmd-lint}, L314 (c): the check stands as it is): the 956 are
  `dangling-doc` errors against a memory directory the replay cannot rebuild for a past date.
  Every failing commit's own wrapper exits non-zero in this checkout. Of the error lines kept (six per commit), 928 commits show only `dangling-doc`
  errors and 28 add a `dangling-anchor` into `bsd-impressions`, one `dangling-local`
  (`c4c2dff8`, `[[#b-1]]` in a plan-12 report) and one `duplicate-doc-id` (`0714a114`, doc id
  `handoff` in two past handoffs). Part of the `dangling-doc` set cites curated memory ids:
  the replay reads today's memory directory (memories have since been renamed and folded,
  and older linters do not fold `-` and `_`), which cannot be rebuilt for a past date, so
  those failures say what each commit's lint reports here, not what it reported on the day.
  The window-2 reading is the present: `./scripts/lint-gmd.sh` at `7446afae` exits 0 (2.3 s),
  so the check is green on today's master.
- **self-audit-section** ({#self-audit}, L314 (a)): the check binds build merges only, a
  merge whose range adds or changes a file under `workflow/implementation_summaries/`, and
  reads those summaries with the merge message. Re-run over the 216 merges: 119 are build
  merges and 116 fail (was 213 under the first form), 22 of them since 2026-11-15 (was 83 of
  85). Corrected (bsd-i1e r1 S3): the 10-line form landed on 2026-11-25 (`9da4a391`, L267), so
  15 of the 22 predate the form they are judged against; since 2026-11-25 the check fails 7
  build merges, each a real miss under the form in force. seen-failing fails 13 merges since
  2026-11-25.
- **seen-failing** ({#seen-failing}, L314 (b)): the check accepts the one-line
  `<file>::<test> E <error>` and a notes table row with the full `<file>::<test>` node id and
  its E line in another cell; a `…` shorthand fails. Re-run over the 216 merges: 149 fail, 32
  since 2026-11-15, the same counts as before. The table form clears none of the 32: the RED
  reports of that window name a test by its bare name (`| `test_t0_8_a_same_key_burst…` |`) or
  by a `…` shorthand, never with its file, and summaries quote the E line on its own line
  apart from the node. Each is a real miss under the ruled forms.
- **registry-row**, **fixed-is-reachable**, **impressions-cap**: each failure predates the rule
  it checks (dates in the table); none since.
- **open-findings**: the two releases since L216 each shipped with open rows not named.

{#reading-body}

## The PostToolUse entry: matcher and per-call cost (L314 (5)) {#post-cost}

The generated PostToolUse dispatcher entry now carries a matcher, the tools its units bind:
`Bash` for the packaged checks (`Bash|Edit` where a local unit binds Edit too). A call of any
other tool no longer starts the entry at all; before, the entry had no matcher and every tool
call ran its bash prefilter (L319: kept for PostToolUse; PreToolUse keeps no matcher in I1.e).
The entry's command was run by `/bin/bash` with the envelope on stdin, in a sandbox project
(the packaged checks only), twice, minutes apart (ORCHESTRATION #timing-conditions):

| Call | Run 1 median / max | Run 2 median / max | Runs each |
|---|---|---|---|
| a Bash call the prefilter rejects (`ls -la`): the bash spawn only | 4.7 / 5.8 ms | 5.9 / 7.6 ms | 30 |
| a Bash call that reaches Python and decides nothing (the literal only in the tool's output) | not measured | 193 / 250 ms | 20 |
| `git commit` in a repo with the generated commit-msg hook (Python, then the leg returns) | 168 / 181 ms | 226 / 260 ms | 10 |
| `git commit` in a repo without it (the checks run on HEAD, all pass) | 440 / 453 ms | 559 / 807 ms | 10 |
| any non-Bash tool call | not started (matcher) | not started | |

Conditions: run 1 at 03:02, load average 7.4 / 10.8 / 12.7, 4 lane runs active (i1c
integration x2, fix348, 311r6 guards); run 2 at 03:04, load 7.0 / 9.5 / 11.9, 4 lane runs
active (i1c integration x2, fix348 final x2). For PreToolUse (the I1.d follow-up's decision):
a call the prefilter rejects costs the bash spawn (5 to 6 ms); one that reaches Python costs
about 0.2 s.

{#post-cost-body}

## bug-410 and bug-412: handoff-ac, and fixed-is-reachable re-read (2026-11-30) {#handoff}

Added by fix-handoff-check after the eleven, with the same method ([[#method]]): each commit
judged by `checks.head_context`, the builtins in-process
(`instruction-check-replay/handoff.py`). The window is every commit of `4027565a`'s history
since 2026-09-01 that changes `workflow/bug_registry.md` or `workflow/bullshit/OPEN.md`
(537 commits). Both checks judge only rows a commit adds or changes, so a commit that
changes neither file passes by construction. {#handoff-window}

- **handoff-ac (bug-410).** The first pass flagged 77 commits (146 problems). Reading them
  turned up two check bugs in the hand-off phrase list. A bare `owner` matched "has no owner
  yet", and the past tense `folded into` matched "notes folded into a pointer"; both
  describe a row and hand nothing off. The list now takes `owner:` / `owner =` /
  `owner task|is`, and `fold(s) into` only. The re-run flags 66 commits and 119 problems
  across 59 rows, all of them real misses under the rule: 115 open rows that hand work to a
  task or an owner with no AC link (the PATTERN's shape, from 2026-09-15 to 2026-11-30), 3
  sightings of bug-136's `[[task-23.5-read-path-and-holder-bounds#bug136-rider]]`, whose
  section never names bug-136, and 1 bug-202 Status linking
  `bsd-task-26.2-r2-remedy-9204814`, a report that was not yet committed at that commit.
  {#handoff-check}
- **fixed-is-reachable with the repaired reader (bug-412).** The old reader stopped at the
  registry's convention comment and judged bug-001..bug-074 only: 32 commits flagged (46
  problems). With `registry_rows` it flags 146 commits (229 problems). 221 are a row newly
  reading `fixed` with no backticked sha (the form before R162; 33 of them
  from 2026-11-15 on, among them bug-357, 367, 381, 382 and 384 on 2026-11-29). 6 are a sha not yet an
  ancestor of the commit that recorded it (bug-093, 126, 245, 249, 331), all reachable from
  master now. 2 are another repository's sha (bug-068 `8a65aa2`, upstream gmd; bug-214
  `74bea2d`, cliquet). Each is a real miss of R162's form; none names a refmatrix fix that
  is off master. The check still judges only rows newly reading `fixed`, so none of them
  stops a commit now. {#handoff-fixed}

## Cost {#cost}

Per commit in the first pass (wall seconds, the slowest seen): `gmd-lint` 5.2 (the lint and
the anchor-parity step), each builtin 2.0 to 3.5 in-process under four parallel workers (one
to five git calls), each local script under 0.1 when its file is not in the commit. The
runner starts every check of an event side by side, so a commit waits for the slowest one,
not for their sum. A real merge through the generated hook in a throwaway clone ran ten
checks in 0.75 s (`git merge --no-ff`, the POP left out: `pop-in-commit` and
`self-audit-section` stopped it). {#cost-body}
