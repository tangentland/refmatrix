---
gmd: "0.1"
id: agent-brief-green-g11a
title: "Brief: green-g11a (ch-builder, GREEN of fix group G11a): seen-failing and fixed-is-reachable"
tags: [agent-brief, green, 0.94.0, g11a]
metadata:
  node_type: brief
  created: 2026-12-08
---

# green-g11a: GREEN of fix group G11a {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-g11a, `ch-builder`. **Kind of work: GREEN of a bug-fix group that holds a major
finding** (G11a: bug-454 = OPEN 0902-r1-B1, bug-469, bug-685; bug-700 folded in): you make
red-g11a's tests pass and never change them. Named teammates get no preloaded skills (bug-642):
read `.claude/skills/dispatch-red-green/SKILL.md`, `self-audit`, `lane-verify`, `mutation-loop`
and `ch-builder-local` first. {#lead}

## Where {#where}

Clone `/Volumes/littlebig/refmatrix-green-g11a`, branch `green-g11a`: master (this brief's
commit) with red-g11a `5bf64711` merged. `scripts/lane-mini.sh`, else `lane-local.sh`; never
slot 7. Your code is `src/refmatrix/checks.py` (and the `seen-failing` and `fixed-is-reachable`
unit texts if their statements change); nobody else is in it.

## Read {#read}

- red-g11a's notes `workflow/implementation_summaries/red-g11a.md`: each case, its E line, each
  guard and the over-wide fix it catches, and its findings 1-3.
- `workflow/bug_registry.md`: bug-454, bug-469 (its fix cell's 2026-12-08 note: master already
  holds bug-630's `215cd81f`; the open defect is the lead's merge never judging a branch-written
  row), bug-685, bug-700, and bug-418, bug-630 (the prior fixes on these paths).
- The finding `workflow/bullshit/2026-11-30-1745-bsd-0902-c4e81660.md` `#b1`.

## Build and tests {#tests}

- **bug-454:** an error cell starts with `E ` or names an exception or failure; an AC id or a
  description is not an error.
- **bug-469:** a merge judges the rows the branch side wrote, whichever parent carries them;
  rows that came from master stay unjudged (bug-630's case must keep passing).
- **bug-685:** in a changed summary, the survivor scan reads only the lines the range adds, and
  a survive word inside a `{#...}` id is not a survivor record.
- **bug-700** (folded; same function and mechanism): a kind counts only from a summary the range
  adds or from lines it adds. It has no RED test: write your own test case beside red-g11a's (a
  merge changing one line of an old `kind: bug fix` summary still needs its new test's E line),
  seen failing before your fix (a bug fix's test, your own function or case, never in RED's).
- Every RED case passes and every guard holds: `tests/test_instruction_checks.py` once on a lane
  at your committed sha with `LANE_GUARDS=1`. Re-run only a test that is wrong, insufficient,
  broken or regressed. `tests/test_deferrals_clean.py`'s red case is bug-701, not yours.
- **Mutants** (per `mutation-loop`, each its own sha): the over-wide fixes red-g11a names (any
  AC-id row refused; the error read from the last cell only; changed summaries dropped; added
  lines scanned without their header; rows judged against the merge base on both sides; reach
  from the first parent only), each killed by the guard it names.

## Artifact {#artifact}

Branch commits; `workflow/implementation_summaries/green-g11a.md` (`kind: feature`, the major
finding's RED/GREEN path): per case the change, the tallies and log names, the mutation table,
self-audit; the Fix and Status cells of bug-454, bug-469, bug-685 and bug-700 on your branch
(`fixed` is set by the lead's merge). Report by SendMessage.

## Hard rules {#hard-rules}

- Read-only against every live store; no filesystem search from `/`; never export
  `REFMATRIX_ROOT`; never edit a RED test.
- Token-conservative: scripts do the work, tallies on screen, full logs to files, targeted reads,
  memory recall at `--k 5`, no subagents, the report written once. Poll anything you run in the
  background inside your turn (bug-487).
- **Orient first:** a recall on seen-failing and fixed-is-reachable (`--k 5`);
  `scripts/rmx-master context` on `builtin_seen_failing`, `_range_summaries` and
  `builtin_fixed_is_reachable`; name what you found.
- **Bugs you see (L599):** fix nothing outside your files; name each in your report with its
  symptom verbatim.
- **Ask (L562)** where the rows are silent or disagree, with the options and your pick. **Time
  box:** as the limits say. Near a limit, ask the lead with the shas done, what is left, the
  amount and why (L558).

limits: tool_calls=400 commits=15 lane_runs=10 active_min=240

## Amendments {#amendments}
- **A1 (green-g11a's report, 2026-12-08): bug-702 folded, and the E-line pick.** (1) Your pick
  (a) stands: E-line entries keep reading a changed summary whole (it errs open, nothing seen;
  bug-700's row stays the kind only). (2) bug-702 (master `e749767c`, your sighting): a survive
  word joined to a name by `-` or `_` (a test id, an anchor id) is part of the name, never a
  survivor record. Write its case beside your bug-700 cases (RED's test id
  `test_builtin[seen-failing/changed-summary-added-survivor-row]` in a mutation-table row,
  killed elsewhere), see it fail at your sha before the fix, fix `_SURVIVE_RE` or its caller,
  run `tests/test_instruction_checks.py` once with `LANE_GUARDS=1` at the fix sha, and one
  mutant (the old pattern back). Add the bug-702 cells and a `#a1` note to your summary.

limits: tool_calls=480 commits=20 lane_runs=13 active_min=300
- **A2 (2026-12-08, the lead): GREEN of bsd-g11a's round** ([[bsd-g11a-92b08e4b]], NO-GO on
  g11a-B1 and g11a-B2; L610: this amendment lives in your clone only and reaches master at the
  merge). Merge red-g11a's head `24f57528` (`/Volumes/littlebig/refmatrix-red-g11a`, branch
  `red-g11a`) into `green-g11a` and make its 27 failing cases pass without changing them; keep
  the four stops that already hold (the `*pass*` E-column row, S4, S5, S6). B1: read a row's
  error by its column (a header naming E or error) and accept `E` after the name in its own
  cell; `pass` is no error. S1, S2 and 0902-r1-B1's description cells close with it. B2:
  `_branch_sides` gives no branch side off the trunk (bsd-g11a's checked line:
  `return parents[1:] if lands_on_trunk else []`). Replay bsd-g11a's four feature merges
  (33.1, 35.4, 34.2, 35.0) and say the stops before and after. Runs before your last pass
  `LANE_GUARDS=0`; your last run, the one the lead merges, takes the default (L609); every run in
  the background, watched in the turn (bug-719). Summary `#a2`. Report once, in your final
  message (L610).

limits: tool_calls=600 commits=40 lane_runs=40 active_min=420
- **A3 (2026-12-08, the lead; clone-only; L611): the short fix for g11a-B1 after bsd-g11a's pass 2**
  (its `#confirm`: commit `e5572c56` on `/Volumes/littlebig/refmatrix-bsd-g11a`, branch
  `bsd-g11a`). In `_table_error` (`checks.py:1361`) read two more forms, as bsd-g11a's patched
  copy does (`/private/tmp/claude-501/s/534013575233/scratchpad/g11a/checks_fix2.py`): a
  backticked `E <text>` in any cell of the row, and a cell that starts like pytest's E line
  (`<Name>Error: …`). Fold C-S1 (`_RENAMED_RE`, `checks.py:1376`: an `xfail(` counts only with
  `strict=True`) and C-S2 (`tests/test_instruction_checks.py:448` names the removed
  `_short_row_error`). The `seen-failing` unit text says a notes table copies each E line, never
  by reference ("the same as 6"; L611, the lead's reading), its VERSIONS row redone (1.4.1 is
  unreleased). Pass cases copied from the real rows bsd-g11a names (green-353's
  `killed, ...: E AssertionError` cell; a plan-24 `exact at base` row); keep every existing
  case and every 0902-r1-B1 plant stopping. Run bsd-g11a's 150-merge replay
  (`scratchpad/g11a/classify_a2.py`, pointed at your new `checks.py`) and put its tally in
  `#a3`: new stops vs base, each read true or false; the bar is 0 false. The final run carries
  the guards (L609), in the background; earlier runs `LANE_GUARDS=0`. Report once, in your
  final message.

limits: tool_calls=800 commits=60 lane_runs=60 active_min=540
