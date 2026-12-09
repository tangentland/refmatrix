---
gmd: "0.1"
id: agent-brief-red-g11a
title: "Brief: red-g11a (ch-builder, RED of fix group G11a): seen-failing and fixed-is-reachable"
tags: [agent-brief, red, 0.94.0, g11a]
metadata:
  node_type: brief
  created: 2026-12-08
---

# red-g11a: RED of fix group G11a {#root}

rel: implements -> [[plan-of-plans#queue]]

You are red-g11a, `ch-builder`. **Kind of work: RED of a bug-fix group that holds a major
finding** (G11a, [[6b-triage#resort-l599]]; open BULLSHIT 0902-r1-B1 = bug-454): you write the
must-fail tests and see each fail at your committed sha, without the fix; a GREEN agent fixes
`checks.py` later and never changes your tests. There is no spec: the registry rows and the
finding are the spec. Named teammates get no preloaded skills (bug-642): read
`.claude/skills/dispatch-red-green/SKILL.md`, `self-audit`, `lane-verify` and `ch-builder-local`
first. {#lead}

## Where {#where}

Clone `/Volumes/littlebig/refmatrix-red-g11a`, branch `red-g11a`, base master (this brief's
commit; it holds 35.3's merge `90fec929`, which changed `checks.py`). `scripts/lane-mini.sh`,
else `lane-local.sh`; never slot 7.

## Read {#read}

- `workflow/bug_registry.md`: bug-454, bug-469 (seen 7, recurring), bug-685 (folded, the same
  function), and bug-418 (the mechanism bug-454 repeats).
- The finding: `workflow/bullshit/2026-11-30-1745-bsd-0902-c4e81660.md` `#b1`.
- `src/refmatrix/checks.py`: `builtin_fixed_is_reachable`, `_range_summaries`,
  `_short_row_error`, `_error_text`, `recorded_survivors`, `builtin_seen_failing`.
- `tests/test_instruction_checks.py`: `_AC7` and `test_builtin` (the generated hook through
  `rmx rules check` in a sandbox repo with real git). Extend `_AC7` with new cases; no new file.

## The tests {#tests}

Every case goes through `test_builtin`'s entry (or, where a case needs two parents built in a way
`_merge` cannot, a sibling parametrized test in the same file through the same entry). Each new
case that must stop the commit fails at your sha for the reason it names (its E line). Each new
case that must pass and passes at your sha guards against an over-wide fix; give that case a
named mutant for GREEN. Seen at HEAD, never assumed.

- **bug-454 (0902-r1-B1): a table row whose only other cell is not an error is refused.**
  - `| test_foo | AC-3 |`, short name with its file in the section: stops (`seen-failing`
    names the test).
  - `| tests/test_x.py::test_foo | AC-3 |`: stops.
  - A description cell (`| tests/test_x.py::test_foo | the parser refuses a bad row |`): stops.
  - Controls that pass: the existing `test-named-in-table-row-plain-error-cell` holds, and add
    an `E AssertionError: …` cell and a cell naming an exception without `E `
    (`ValueError: bad row`).
- **bug-469: `fixed-is-reachable` judges only the rows the branch wrote.**
  - An agent's merge of master into its task branch, where master's side added a `fixed <sha>`
    row whose sha is on master but not on the branch's local `master` ref (the clone layout
    every agent has): passes.
  - The lead's merge of a task branch into master, where the branch side adds a `fixed <sha>`
    row whose sha is not reachable from master: stops.
  - A plain commit adding such a row: stops (the existing `sha-not-ancestor` case may already
    hold it; name which).
- **bug-685: the survivor scan reads only what the range adds.**
  - A range that changes one line of an old summary holding a resolved "3 survived" line
    elsewhere: passes.
  - An added line whose only survive word sits in an anchor id (`{#fold2-survivors-body}`):
    passes.
  - Control: an added line recording a surviving mutant with no killing test: stops.

## Artifact {#artifact}

Branch commits (tests only); `workflow/implementation_summaries/red-g11a.md`: each case, its row,
its E line at your sha (as `<file>::<test>[<case>] E <line>`, which the merge check reads), the
must-pass guards and their mutants, the log name. Report as text by SendMessage.

## Hard rules {#hard-rules}

- Read-only against every live store; no filesystem search from `/`; never export
  `REFMATRIX_ROOT`; tests and their fixtures only (no `src/`, `scripts/` or unit change).
- Run your tests once on a lane at your committed sha with `LANE_GUARDS=1` (`test_builtin` is a
  `repo_guard`): `tests/test_instruction_checks.py` only; no importer sweep.
- Token-conservative: scripts do the work, tallies on screen, full logs to files, targeted reads,
  memory recall at `--k 5`, no subagents, the report written once. Poll anything you run in the
  background inside your turn (bug-487).
- **Orient first:** a recall on seen-failing and fixed-is-reachable (`--k 5`);
  `scripts/rmx-master context` on `builtin_seen_failing` and `builtin_fixed_is_reachable`; a
  registry search on Families `generated-config`, `test-isolation` and `docs-process` with the
  words seen-failing, fixed-is-reachable; name what you found.
- **Bugs you see (L599):** log nothing and fix nothing outside your tests; name each in your
  report with its symptom verbatim.
- **Ask (L562)** where the rows are silent or disagree, with the options and your pick; go on with
  what the answer does not change. **Time box:** as the limits say. Near a limit, ask the lead
  with the shas done, what is left, the amount and why (L558).

limits: tool_calls=300 commits=10 lane_runs=4 active_min=150

## Amendments {#amendments}
- **A1 (2026-12-08, the lead): RED of bsd-g11a's BULLSHIT round** ([[bsd-g11a-92b08e4b]]: NO-GO,
  g11a-B1 and g11a-B2 hold G11a's merge; 0902-r1-B1 stays open). Fetch green-g11a's head
  `92b08e4b` (`/Volumes/littlebig/refmatrix-green-g11a`, branch `green-g11a`) and merge it into
  `red-g11a`; write the cases in `tests/test_instruction_checks.py` beside your first wave and
  see each fail at that merge for the reason it names (its E line in your summary's `#a1`).
  1. **g11a-B1** (`#b1`): seen-failing reads a row's error by its column. Pass cases copied from
     real notes rows: an E column headed like "E at the RED sha (log)" whose cells have no `E `
     prefix (red-331, red-331b, red-354's tables), and a mutation row `killed by …::test E …`
     inside the name's own cell. Stop cases: 0902-r1-B1's six description-cell plants (the
     report's list: "the check fails a row…", "asserts…", "raises ValueError…" and the rest)
     and the AC-id forms you already have.
  2. **g11a-S1** (`#s1`, folded): the prose branch's three accepted non-E forms each stop.
  3. **g11a-S2** (`#s2`, folded): a bare or emphasised `pass` ("*pass* at 825664a2") is no E line.
  4. **g11a-B2** (`#b2`): off the trunk no row is the branch's. Pass cases: RED into GREEN and
     GREEN into RED after either side merged master (the report's S1-S3b shapes), and a
     clone-of-clone merging dev master through `FETCH_HEAD`; stop cases stay: a bad `fixed` row
     in the lead's merge, an octopus, RED-through-GREEN (S4-S6).
  Real git repos under a short `mkdtemp()` root, the check run through its entry point
  (`rmx rules check` / the hook context), as your first wave did. One lane start at the merge
  (the lanes carry the repo guards by default, L608). Report.

limits: tool_calls=420 commits=15 lane_runs=6 active_min=240
