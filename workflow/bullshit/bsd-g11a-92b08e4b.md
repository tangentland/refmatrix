---
gmd: "0.1"
id: bsd-g11a-92b08e4b
title: "ch-bsd shared-code pass of G11a (seen-failing and fixed-is-reachable) 6e4de1d6..92b08e4b: 2 BULLSHIT hold the merge; 0902-r1-B1 not closed; 2 SKETCHY, 3 MEH"
tags: [ch-bsd, report, shared-code-pass, g11a, bsd-pass, checks]
metadata:
  node_type: report
  created: 2026-12-08
---

# bsd-g11a: shared-code pass of G11a, 6e4de1d6..92b08e4b {#root}

rel: implements -> [[agent-brief-bsd-g11a]]
rel: evidence-for -> [[bug_registry#bug-454]]
rel: evidence-for -> [[bug_registry#bug-469]]
rel: contradicts -> [[ledger-rulings#rulings]]

Written 2026-12-08T15:53-0800 by bsd-g11a (`ch-bsd`). Range `6e4de1d6..92b08e4b` (red-g11a's
cases, green-g11a's fix and A1), read on branch `bsd-g11a` at `ed58f356`. No lane run (0 of 4):
every probe loaded `checks.py` at `6e4de1d6` (base) and `92b08e4b` (head) and ran the builtin
through the context builders `rmx rules check` uses (`head_context` / `hook_context`, then
`demote_off_trunk`, then `run_builtin` with the `RMX_CHECK_*` variables), on throwaway git repos
and on a `--shared` throwaway clone of the dev tree (master `b488b203`), all under the
scratchpad. No store touched. GREEN's verify log was read (`green-g11a-a1-verify`: 1 failed
(bug-701), 970 passed at the code sha `394f3e61`); `git diff --numstat 5bf64711 92b08e4b --
tests/` is `25 0`: no RED line changed. {#lead}

**Verdict.** Two BULLSHIT hold the merge. G11a's seen-failing no longer reads the E column that
the project's RED notes use (L314 (3)'s table row). Replayed over master's last 20 lead merges,
it newly stops 3 of the 4 feature merges with 20 problems, 16 of them false ([[#b1]]). Its
fixed-is-reachable judges master's rows as a branch's on a RED/GREEN merge made after one side
merged a newer master. That is bug-469's symptom in a shape bug-630's fix passed. 4 of the 39
branch-internal merges in that history newly stop ([[#b2]]). 0902-r1-B1 is not closed: its AC-id
forms stop now, but a description cell that names a failure still passes
([[#open-0902]]). Two SKETCHY and three MEH become bug rows. {#verdict-lead}

## Orient {#orient}

- Recall ("seen-failing fixed-is-reachable", k 5): `reference_merge_check_runs_deployed_rules`
  (the merge check runs the deployed `rmx`, so a sighting can be the deployed build),
  `reference_probe_commit_without_checkout`, `feedback_verify_fix_reachable_from_master`,
  `feedback_compare_failures_by_error_not_name`.
- Impressions on guards that cannot fire: SA-6's class (`guard_cannot_fire`,
  `same_input_guard`) and `imp-remedy-guards-unpinned`. The live question was whether the new
  guards' fixtures cover the forms real notes use. They do not: every pass control names an
  exception class ([[#b1]]).
- Registry: bug-418 (the no-error words), bug-630 (merge parents, fixed `215cd81f`),
  bug-574/637 (survivors), bug-454, 469, 685, 700, 702 as briefed. L314 (3) in
  [[ledger-rulings#rulings]] defines the table form. {#orient-body}

## Findings {#findings}

### BULLSHIT g11a-B1: seen-failing no longer reads the E column of a RED notes table {#b1}

**Site:** `92b08e4b:src/refmatrix/checks.py:1328` (`_row_error`) "return \"\" if others else None",
introduced by `b8ed1112`; with `92b08e4b:src/refmatrix/checks.py:1364` (`_error_text`), which
drops the name's own cell before reading the row.
**What:** a table row's error is now its `E …` cell, else the first cell matching
`_FAILURE_CELL_RE` (an `…Error` class, `assert…`, `fail…`, `timed out`, a non-zero `exit N`),
else none. The project's RED notes put the E line in a column headed `E at the RED sha (log)`
or `E (lane …)`, with no `E ` prefix and usually no class name (`` `entities slots 1 -> 2` ``,
`` `No such command 'section'` ``). Mutation tables give the killing test and its E line in one
cell (`killed by tests/…::test_x E AssertionError: …`, or `` `test_x[case]`: E `…` ``). That is
the form the survivor rule itself requires. Neither form is read.
**Evidence:**

- Replay of master's last 20 lead merges, base against head (`replay.log`, `classify.log`).
  Four seen-failing verdicts change:
  - 33.1 `079865ea`: pass → 12. 11 are E lines head cannot see: red-331's and red-331b's
    E columns (for example red-331.md:39 `` `ingest: facts.log grew by 306 bytes …` `` under
    `E at the RED sha (log)`) and green-331.md:272's same-cell E. One is real
    (`` *pass* at 825664a2 (guards) ``, [[#s2]]).
  - 35.4 `71b748ef`: pass → 5. 4 are false: red-354.md:61, 62 and 64 under `E at the RED sha`,
    and green-354.md:122's same-cell `E`. One is real: bug-690's test is named only beside a
    description.
  - 34.2 `bd06cf73`: pass → 3. One is false: green-342.md:108, M5's
    `killed by tests/test_verbs_memory_recall.py::test_session_start_hook_delivers_the_live_successors_and_no_amendment_line E AssertionError: amended_by printed …`,
    the line the lead rewrote in `536f1731` so that the merge check would pass. Two are real:
    the tests of 342-B1 and bug-705 are named only beside their `342-B1` / `bug-705` cells,
    which is B1's own form, caught in real history.
  - 35.0 `076f19c6`: 8 → 0. These are bug-685's old survivor rows, and this is the intended
    change.

  In total, 20 new stops: 16 false and 4 real.
- Plants through the lead's merge (`q1.log`): `| node | AC-3 | E AssertionError: x |`,
  `| node | ValueError: bad | AC-3 |` and `| node | assert 0 == 1 |` pass. The real rows above
  stop.

**Why it's bullshit:** after 0.94.0 deploys, the lead's merge check stops every feature whose
RED notes use the standard table. That is 3 of the last 4 feature merges. The lead then rewrites
dozens of notes cells to add `E ` or overrides the check, and an overridden check stops being
read. This breaks a real entry point (the merge check: the PostToolUse leg and the commit-msg
hook), `bsd-pass` `#severity` (1). It also contradicts L314 (3): "a notes table row that carries
a full `<file>::<test>` node id and its E line". `_table_row_with_e_line`'s docstring, 30 lines
above the change, still shows `| test_x.py::test_y | AC-1 | <E> |`.
**Origin:** GREEN built the rule that the bsd-0902 B1 Fix line
([[bsd-0902-c4e81660#b1]]) and the green-g11a brief's `#tests` bullet prescribed. That ch-bsd
text led a builder astray (`bsd-pass` `#docs`). No RED control and no SA-1 run tested it against
a real notes table: every pass control names `AssertionError` or `ValueError`, and SA-1's
real-history run used 35.0's merge, which has no RED E table.
**Fix:** read a row's error by its column. A cell under a header naming `E` or `error` is the
error (L314 (3)). An `E <text>` after the name inside its own cell counts (the survivor rule's
form). A row in a table with no such column needs an `E ` cell, as now. The no-error words learn
bare `pass` and emphasis ([[#s2]]). Update the seen-failing text (1.4.1 says only "an AC id is no
error") and `_table_row_with_e_line`'s docstring. Plants: red-331.md:39, red-354.md:61 and
green-342.md:108 as found must pass. B1's two forms, a description with "fails", and
`*pass* at <sha>` under an E header must stop. Then replay the 4 merges above: 16 back to pass
and 4 still stopped.
**Recorded mechanism:** NO. This is new: the reader is too narrow. It is the converse of
0902-r1-B1.
**Self-audit question:** SA-1 (a replay over the recent feature merges shows the 16 false stops
in 20 s).
**Prior knowledge:** `ledger-rulings#rulings` (row L314 (3), 2026-11-27); reach: read (GREEN
changed `_error_text`, which sits beside `_table_row_with_e_line`, whose docstring quotes
L314); class: check-gap (no test pins an E cell without a class name or an `E ` prefix).

### BULLSHIT g11a-B2: off the trunk, fixed-is-reachable judges master's rows as the branch's {#b2}

**Site:** `92b08e4b:src/refmatrix/checks.py:1129` (`_branch_sides`) "refs = _trunk_refs(env.repo)",
introduced by `b8ed1112`. The same commit deleted bug-630's warning at `6e4de1d6`
checks.py:1115-1117 ("Not \"the trunk's side\": which parent is the trunk's depends on time …
and a clone's master is stale").
**What:** for a merge that does not land on the trunk, every parent that no trunk ref reaches is
a "branch side". Every row it holds changed since the octopus merge base is judged, and off the
trunk any such row fails "not on master". On a RED/GREEN merge neither parent is reachable from
the trunk, so `fixed` rows that one side brought in from a newer master are judged as the
branch's.
**Evidence:**

- Plants (`q2.log`): S3 (RED into GREEN, after GREEN merged master that fixed bug-001) and S3b
  (GREEN into RED). Both pass at base and stop at head, while being made and once made, with
  "bug-001 newly read fixed in a commit that is not on master". S2 is a clone whose origin is
  another clone, merging dev master through `FETCH_HEAD` (10 littlebig clones have such an
  origin). It also passes at base and stops at head.
- Replay B (`replay.log`): the 39 branch-internal merges under the last 20 lead merges, with the
  trunk refs set to master as it stood at each merge's time. 4 newly stop:
  - `97ebeeaa` (red-342 merging green-342: bug-690..695)
  - `66a55566`, `779d926a`, `fa7a84c3` (green-350 merging red-350b: bug-669, 670, 679)

  All 4 pass at base.
- The brief's line "rows that came from master stay unjudged (bug-630's case must keep passing)"
  is broken by the change.

**Why it's bullshit:** after 0.94.0 deploys, an agent's RED/GREEN merge made after either side
merged master is told "fix it and amend before the lead merges". The rows it names are ones
master fixed. That is bug-469's symptom (recurring, seen 7 times), which this range records as
`fixed`. It returns in a shape bug-630's fix passes, so the hook is broken for that shape
(`#severity` (1)). An agent that obeys the message reverts master's `fixed` rows.
**Fix:** off the trunk there is no branch side: `return parents[1:] if lands_on_trunk else []`.
bug-630's rule already judges what an off-trunk merge itself writes, and a branch's own `fixed`
commits were judged as commits. Checked on a patched copy (`q2fix.log`): S1-S3b and S7-S9 pass,
and S4-S6 (a bad row in the lead's merge, an octopus, RED's row through GREEN) stop. Add S3 as
RED's case. `_trunk_refs` is then dead.
**Recorded mechanism:** ALREADY ON RECORD as bug-469 (and bug-630's mechanism):
`checks::builtin_fixed_is_reachable`. This is a re-find, so there is no escalation. It is rated
by consequence. bug-469 stays open.
**Self-audit question:** SA-1, SA-3 (GREEN's 14 real merges held no RED/GREEN merge made after a
master merge; the census of merge shapes missed it).
**Prior knowledge:** `finished-bugs#bug-630` (2026-12-07); reach: brief (the green-g11a brief
quotes bug-630's case and "rows that came from master stay unjudged"); class: check-gap
(bug-630's four `test_merge_being_made` cases hold no branch-into-branch shape).

### SKETCHY g11a-S1: seen-failing's prose branch accepts a line with no E line for the test {#s1}

**Site:** `92b08e4b:src/refmatrix/checks.py:1554` (`builtin_seen_failing`)
"if (re.search(r\"(?:^|\\s)E\\s+\\S|\\b(?:renamed|xfail)\\b\", ln)" (introduced by `e8c85a5c`,
before the range), with `_error_text`'s prose return and `_names_no_error(None)` (False).
**What:** these lines pass at base and at head (`q1.log`):

- `- node: its E line is in #cases` (the error read is "line is in #cases")
- `- E lines: see node and AC-3` (the `E` comes before the node; the error is `None`, which is
  taken as given)
- `| node | AC-3 | not an xfail |`
- `- node (AC-3, not renamed)`

"E line" is this repo's everyday phrase. **Consequence:** rule 7's one mechanical check passes a
test that was named only in prose. No real case was measured. **Recorded:** bug-418's site and
mechanism: the fix's gap, re-found, so no escalation. **Fix:** in the prose branch, take the E
only after the node and refuse `None`. Accept `renamed` / `xfail` only as `renamed from` /
`xfail(strict` with a reason. Fold it into g11a-B1's round (same function).

### SKETCHY g11a-S2: the no-error words miss bare `pass` and emphasis {#s2}

**Site:** `92b08e4b:src/refmatrix/checks.py:1348` (`<module>`)
"r\"(?i)[`'\\\"]*(?:none|n/?a|nothing|passe[sd]|no error|[-\\u2013\\u2014]+)(?![\\w/])\")"
(introduced by `ca6d02f7`).
**What:** 33.1's merge accepted `` *pass* at 825664a2 (guards) `` as the E line of
`test_a_replay_of_the_log_equals_the_catalog` at base. That is a guard that passes at the RED
sha. Head stops it only because the cell names no failure word. g11a-B1's column fix would
accept it again. **Consequence:** a test never seen failing passed rule 7 (real, 33.1).
**Fix:** strip `*` and `_` before the match and add `pass`. Fold it into g11a-B1's round.

### MEH g11a-M1: the survive-word narrowing drops two spellings no record uses {#m1}

`_SURVIVE_RE` (`394f3e61`) no longer reads `| M3 | -survived |` or `M3 survived-the-suite`. Both
stopped at base and pass at head. `_survived_` was never read (`q3.log`). Master's `workflow/`
and `docs/` hold 0 survivor records in these spellings. `survived:` and `**survived**` still
stop.

### MEH g11a-M2: a moved summary is an added file and is read whole {#m2}

With `--no-renames`, a branch that moves an old `kind: bug fix` summary gets the whole file read,
so the kind exempts the branch's new tests at base and at head (`q3.log`), and its old survivor
rows return (bug-685's shape). No summary has ever been renamed on master (0).

### MEH g11a-M3: a later `--head` judgment treats an agent's merge as the lead's {#m3}

Once an off-trunk merge reaches master, `trunk_ok` (an ancestor of master) makes its master
parent the "branch side". A replay then stops it on a no-sha `fixed` row on master's side (S10b,
`q2.log`). GREEN disclosed this (`#picks`). It has no live path: the PostToolUse leg judges at
commit time. It misjudges AC-9-style history replays. g11a-B2's fix does not change it. Testing
first-parent ancestry would.

## Answers to the brief's questions {#answers}

1. **0902-r1-B1:** B1's two forms stop (plants `B1-node-ac`, `B1-short-ac`), and so does a
   description cell with no failure word. Cells that name a failure still pass at head, in 6
   plants:
   - `the check fails a row with no E cell`
   - `asserts the stop names the row`
   - `must fail`
   - `the failing state of AC-3`
   - `raises ValueError on a bad row`
   - the short form of these

   On 35.4's real notes, five description cells were read as errors. Examples: "the timed-out
   toolkit's session is not killed (`os.killpg` off)", and a cell naming `BaseException`
   (`hole.log`). The prose forms are [[#s1]]. A node id in prose followed by an AC alone stops.
   {#open-0902}
2. **bug-469:** the lead's merge now judges the branch's rows. A bad row stops in a plain merge,
   in an octopus and through RED into GREEN (S4-S6). A merge of a branch that merged master is
   clean (S7). An agent's merge of `origin/master` with a stale local master passes (S1). RED
   into GREEN, GREEN into RED and the clone-of-clone merge stop falsely ([[#b2]]).
3. **bug-685, 700, 702:** a changed old summary no longer exempts the merge or stops it on an old
   line, both in the plants and in 35.0's real merge (8 → 0). The survive-word rule loses no real
   record ([[#m1]]). A moved summary still does both ([[#m2]]).
4. **Real history:** the four seen-failing changes and the four fixed-is-reachable changes are
   above. fixed-is-reachable changes no verdict on the 20 lead merges. The merge of green-g11a
   itself (`merge-tree` onto `b488b203`) passes both checks at base and at head.
5. **The deployed gap:** the units call `rmx rules builtin <name>`, the deployed build, on the
   clone's git state. When 0.94.0 deploys, every clone, whatever its base, gets G11a's logic at
   once:
   - g11a-B2 stops in-flight RED/GREEN merges.
   - seen-failing runs only on trunk merges (off-trunk merges are demoted), so g11a-B1 hits the
     lead's merges of features whose RED notes were already written to 1.4.0's text, which
     never asked for `E `.
   - A clone on an old base shows 1.4.0's unit text beside 1.4.1's behaviour: "a summary … the
     branch adds or changes" against added lines only.
   - The range adds no builtin name and no unit, so there is no new 0930-CF1 site.
   - Until the deploy, the lead's merge is judged by 0.93.2.

## Self-audit answers checked {#self-audit-check}

- GREEN SA-1 (35.0's merge, 8 survivor rows gone): reproduced on the lead's merge `076f19c6`
  (8 → 0). The sample was the wrong one for bug-454 ([[#b1]]).
- GREEN SA-1, 14 merges: reproduced, with no change on the lead merges. RED/GREEN merges were
  not sampled ([[#b2]]).
- SA-10: RED's E lines and m1-m8 hold. The logs exist in green-g11a's `review-output/`.
- SA-8: bug-701 and the E-line pick were handed to the lead. No deferral and no mock in the diff
  (sweeps empty).

Test discipline: cases were added to `test_builtin` through the real commit-msg hook. There is no
new file, no patched guard input and no real wait.

## Carried over {#carried-over}

- 0902-r1-B1 (BULLSHIT): still open ([[#open-0902]]). g11a-B1's column fix closes it.
- Not in range, still open: t02-r1-S4, 294a-r1-s-2, h1b-r1-S3/S4, i1b3-r1-S3, 311r6-c-S1,
  m3-S1/S2, 0890-r1-S1/S4, 0890-c-C1, i1g-early-B1/G1, 0930-CF1 (no new site here), 634-B1/B2/B3,
  0940-CF1 (GREEN ran the guards, `LANE_GUARDS=1`, as L608 asks), 680-B1/B2.

## For the lead to persist {#for-the-lead-to-persist}

| id | report | level | question | prior | reach | class | finding (one line) | consequence | owner / next | opened |
|---|---|---|---|---|---|---|---|---|---|---|
| g11a-B1 | [[bsd-g11a-92b08e4b]] | BULLSHIT | SA-1 | ledger-rulings#rulings | read | check-gap | seen-failing no longer reads a notes table's E column (L314 (3)) or an `E` inside the name's cell: 16 false stops in the last 3 feature merges | every feature merge with a standard RED table is stopped after 0.94.0 | green-g11a, before the merge: read the error by column, plants, replay the 4 merges | 2026-12-08 |
| g11a-B2 | [[bsd-g11a-92b08e4b]] | BULLSHIT | SA-1, SA-3 | finished-bugs#bug-630 | brief | check-gap | off the trunk, `_branch_sides` judges rows one side brought from master: RED↔GREEN merges after a master merge stop (4 of 39 real merges) | bug-469's false "not on master" on agent merges after 0.94.0 | green-g11a, before the merge: no branch side off the trunk; S3 as a RED case | 2026-12-08 |

Bug rows (ids from the lead): g11a-S1 and g11a-S2 (fold into g11a-B1's round), g11a-M1,
g11a-M2, g11a-M3. bug-454 and bug-469 stay open, so do not write `fixed` at this merge. The
bsd-0902 B1 Fix line ([[bsd-0902-c4e81660#b1]]) prescribed the narrow rule; please annotate it.

Impressions: `IMPRESSIONS.md` is at its 50-line cap, so these two wait for the lead's fold:

- 2026-12-08 (G11a pass): A REMEDY'S PASS CONTROLS MUST BE REAL ROWS: every control named an
  exception class, so a reader too narrow for the project's own E column passed review. Copy
  three real notes rows into the controls. {#imp-controls-from-real-rows}
- 2026-12-08 (G11a pass): A MERGE-SHAPE FIX NEEDS BRANCH-INTO-BRANCH: master-into-branch and
  branch-into-master were tested; RED↔GREEN after a master merge is the shape that broke.
  {#imp-branch-into-branch}

## Verdict {#verdict}

DIRTY: 7 findings (2 BULLSHIT, 2 SKETCHY, 3 MEH), plus 0902-r1-B1 still open. **NO-GO** for the
merge until g11a-B1 and g11a-B2 are fixed and confirmed.

## Confirm (pass 2): green-g11a A2 at 9b8048fb {#confirm}

rel: depends-on -> [[green-g11a#a2]]

Written 2026-12-08T17:40-0800 by bsd-g11a (A1 of its brief). green-g11a `9b8048fb` merged into
`bsd-g11a` at `8eda3689` (the brief's add/add conflict kept this branch's A1). No lane run. The
probes ran the A2 `checks.py` beside base (`6e4de1d6`) and G11a (`92b08e4b`), as in pass 1:

- 50 seen-failing plants through the lead's merge (`c1.log`).
- Pass 1's merge plants for fixed-is-reachable (`q2.log`, A2 column).
- seen-failing over master's last 150 lead merges, base against A2 (`replay_sf.log`, 30 s),
  with each new stop classified (`classify_a2.log`).
- fixed-is-reachable over the 49 branch-internal merges under the last 40 (`replay_a2.log`).
- One probe fix on a patched copy (`checks_fix2.py`, `c_fix2.log`, `replay_sf_fix2.log`).

GREEN's logs were read: `green-g11a-a2-verify-guards` at `00272737` (1 failed, bug-701; 1001
passed) and the nine `green-g11a-mut-a2-*` logs, each killed (1-2 failed).
`9b8048fb` changes only the summary after `00272737`. {#confirm-lead}

**Verdict.** g11a-B2 holds. 0902-r1-B1 closes. g11a-B1 does not hold: the 16 false stops it named
pass, but A2 refuses 45 real E lines in two more shapes that base read. g11a-B1 stays open and,
after pass 2, goes to the user (`bsd-pass` `#confirm`). The code the fixes touched has 2 new
SKETCHY (one line each, folded into g11a-B1's round) and 3 MEH, which stay here (L610).
{#confirm-verdict}

### g11a-B1 does not hold {#confirm-b1}

- **Holds for what it named.** Pass 1's 16 false stops pass: 33.1's 11, 35.4's 4 and 34.2's 1.
  So do the plants `real-red331-e-column`, `real-red354-e-column`, `real-green342-killed-by` and
  `real-green354-same-cell`. B1's 4 real stops still stop.
- **Does not hold.** A2 removed the failure-word reader, and these two real shapes now stop.
  Base read both by the last cell and G11a by the class name; A2 reads neither.
  - 35.3 `90fec929` (2026-12-08), 2 tests. green-353's mutation table
    `| # | mutation | killing test | result |` gives the E inside the result cell, after the
    log: ``killed, `g353-mut-16h`: `E AssertionError: --head: …` ``. That cell is not under an
    E column, does not start with `E` and does not hold the name.
  - Plan 24's RED notes, 43 tests: 24.5 `facb3dbd`, 24.6 `e261da5e`, 24.7 `054424f0`, 24.8
    `9c7662c4` (2026-12-05/06). Their table is `| # | node | predicted | exact at base |`, with
    pytest-shaped E text under `exact at base` or `predicted` (`` `AssertionError: claude
    plugin tag read no marketplace entry at 0.91.0: …` ``, `` `KeyError: 'types'` ``).
- **Replay, 150 lead merges, base against A2.** 11 verdicts change: 64 new stops, and 8 gone
  (35.0's bug-685 rows). The 64 new stops are:
  - 45 false: the two shapes above.
  - 9 E-by-reference: 24.6 and 24.7 rows that read `the same` / `the same as 6`. This is a
    question for the lead ([[#confirm-for-the-lead]]).
  - 10 true by the letter: the tests of 342-B1 and bug-705; 35.4's tests for bug-690 to bug-693;
    33.1's `*pass*` guard; 26.10's guard ("none: green at base by design"); 24.4's AC-3 row.
- **The four new 35.4 stops are real.** green-354.md:170-172 (`| row | fix | its test |`) names
  each test beside a description only, and no line in the range gives its E. GREEN's account
  holds.
- **Probe fix** (a patched copy, not a branch). In `_table_error`, also take two more cells:
  - a backticked `` `E <text>` `` inside any other cell;
  - a cell that starts the way pytest's E line does (`[module.]<Name>Error|Exception|Exit|…:`).

  Plants: 39 of 50 come out as wanted. The other 11 are the ones A2 also misses
  ([[#confirm-new]]), and no 0902-r1-B1 plant reopens. Replay: the new stops drop from 64 to
  19, which are the 10 true and the 9 by reference; 0 are false.
- **Level.** BULLSHIT, as in pass 1: the merge check falsely stops features whose notes use
  these shapes. They are 5 of the last 150 lead merges, and 35.3's shape is from today.
  **Site:** `9b8048fb:src/refmatrix/checks.py:1361` (`_table_error`) "return \"\" if others else
  None", introduced by `a3f9edca` (the failure-word reader removed).
  **Self-audit question:** SA-1. The miss is mine first. Pass 1's Fix line named only the
  shapes in a 20-merge window, and GREEN replayed the same four merges. The same replay over 150
  merges takes 30 s and shows every shape. {#confirm-b1-body}

### g11a-B2 holds; 0902-r1-B1 closes; S1 and S2 hold {#confirm-closed}

- **g11a-B2.**
  - The pass-1 merge plants with the A2 code, being made and once made: S1-S3b and S7-S9 pass,
    S4-S6 stop.
  - Replay: the 49 branch-internal merges under the last 40 lead merges have 0 verdict changes
    against base, and pass 1's four (`97ebeeaa`, `66a55566`, `779d926a`, `fa7a84c3`) pass.
  - The mutant `mG` is killed. `_trunk_refs` is gone and nothing references it.
  - bug-718 (judged later, once on master) is unchanged, as recorded.
  - **Closes with `a3f9edca`.**
- **0902-r1-B1.** At A2, and under the probe fix, the AC-id forms and the six description plants
  stop: `the check fails …`, `asserts …`, `must fail`, `the failing state …`, `raises
  ValueError …`, and the short form. **Closes with `a3f9edca`.** The remaining description path
  is theoretical ([[#confirm-new]], C-M2).
- **S1 and S2 (folded).** These all stop: the E before the node, the `E line(s)` phrase, a bare
  or negated `renamed`/`xfail`, and `*pass*` or bare `pass` under an E column. A prose
  `- node: E AssertionError: x` passes. {#confirm-closed-body}

### New in the code the fixes touched {#confirm-new}

- **C-S1 SKETCHY.** `9b8048fb:src/refmatrix/checks.py:1376` (`<module>`) `_RENAMED_RE` accepts
  any `xfail(`, so `xfail(strict=False, …)` and `xfail(reason=…)` exempt a test from rule 7.
  Its comment says `xfail(strict…` and the unit text says "strict-xfail". A non-strict xfail
  never has to fail. Fix (one line): `xfail\(\s*strict\s*=\s*True`.
- **C-S2 SKETCHY (docs).** `tests/test_instruction_checks.py:448` names `_short_row_error`,
  which `a3f9edca` removed. Fix: one line.
- **C-M1 MEH.** The reason words accept an unrelated rename on the test's line (`…: the fixture
  was renamed: see #a1`, `the helper renamed to _x`) and miss `isn't renamed:`. This is still
  narrower than base's any-word rule.
- **C-M2 MEH.** `_E_HEADER_RE` takes any header cell with a bare `E` or `error(s)` as the E
  column, so `expected error`, `the errors it catches`, `error handling` and `what it pins
  (E below)` read a description as the error. Of the 122 such header cells in master's
  `workflow/`, 14 are not E columns (`errors`, `Symptom / error`, `strat O/E`, POP cells), and
  none of them heads a table that names tests.
- **C-M3 MEH.** The prose gate (`checks.py:1587`) needs whitespace before `E`, while
  `_E_AFTER_RE` also accepts a backtick, so `` `node` `E AssertionError: x` `` stops. Base stops
  it too.

{#confirm-new-body}

### For the lead {#confirm-for-the-lead}

- **E by reference (L562).** Rows in plan 24's RED notes read `the same` / `the same as 6`. Base
  passed them by the last cell; any reader that needs the error on the line stops them. My pick:
  the notes copy the E line, and the unit text says so.
- **The merge's own check.** green-g11a copied this report from master instead of merging
  master, so the report enters the merge's range as an added file. Merged by `merge-tree` onto
  `ffa97476`:
  - deployed 0.93.2's seen-failing stops on red-g11a.md's quotes of bug-685's lines;
  - master's current code stops on this report's g11a-M1 line;
  - A2's code passes both checks.

  By `reference_merge_check_runs_deployed_rules`, the merge stands on the dev code's pass.
- **OPEN rows.**
  - g11a-B1: open, to the user.
  - g11a-B2: `fixed a3f9edca`.
  - 0902-r1-B1: `fixed a3f9edca`.

  Both closes stand once `a3f9edca` is reachable from master. C-S1 and C-S2 fold into the round
  that takes g11a-B1. C-M1 to C-M3 stay in this report (L610).
- **Impression for the fold** (IMPRESSIONS.md is at its cap on this branch): 2026-12-08 (G11a
  confirm): A READER OF FREE-FORM NOTES IS CENSUSED OVER THE WHOLE LEDGER, NOT A WINDOW: 20
  merges held one table shape and 150 held four, in 30 s. {#imp-census-the-whole-ledger}

{#confirm-lead-body}

### Verdict of the confirm {#confirm-verdict-final}

DIRTY: g11a-B1 still open (BULLSHIT, to the user), g11a-B2 and 0902-r1-B1 closed with `a3f9edca`,
2 new SKETCHY and 3 MEH. **NO-GO** while g11a-B1 is open, unless the user rules otherwise.
