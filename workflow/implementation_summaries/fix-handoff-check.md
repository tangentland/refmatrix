---
gmd: "0.1"
id: impl-fix-handoff-check
title: "fix-handoff-check: bug-410's handoff-ac check, bug-412's one registry reader, bug-418's E-none rule"
tags: [implementation-summary, checks, hand-off, registry, bug-410, bug-412, bug-418]
metadata:
  node_type: implementation-summary
  status: complete
  created: 2026-11-30
---

# fix-handoff-check {#root}

rel: implements -> [[agent-brief-fix-bsdpass-l369#amendments]]
rel: implements -> [[bsd-pattern-handoff-without-sibling-ac#sixth]]

bug-410 is the class fix for PATTERN handoff-without-sibling-ac (6th sighting,
bsd-h1c3-early B1). Registry rows gave H1.c3 work that its spec never named. While building
the check, I found bug-412: the registry row reader saw 44 of the 394 rows. {#lead}

## The rule as built {#rule}

- **Packaged check `handoff-ac`** (`src/refmatrix/templates/checks/handoff-ac.md`, 1.0.0, a
  commit check bound like `registry-row`, `run: rmx rules builtin handoff-ac`).
- **Which rows are judged:** only rows this commit adds or changes, compared with its first
  parent (a merge: the branch's rows). Old rows are not exempted by date. They are held to the
  rule the next time they are touched. Closed registry rows (`fixed`, `superseded`, ...) are
  never judged.
- **How a row says it hands off:** a registry row whose Status is open and whose Status or Fix
  cell matches the phrase list (`owner:` / `owner =` / `owner task|is`, `fold(s) into`,
  `handed to` / `hand off to`, `<x>'s area`; a bare `owner` and the past `folded into` were
  dropped after the replay found them describing, not handing off). An OPEN.md row whose level reads `handed off` (the column value that already
  exists there).
- **The link:** `[[<spec-id>#<ac-anchor>]]`, written in the registry's Status cell
  (`open → [[spec#ac]]`, the shape bug-136 already used) or in OPEN.md's `owner / next` cell.
  Fix-cell links are evidence, not hand-offs, so they are not judged. Every link in those two
  cells is judged, whether or not the row hands off.
- **Fails:** a hand-off with no link; a link whose doc id matches no file, or more than one, at
  the commit (frontmatter `id:`, then the file stem); an anchor the doc does not carry; a
  section that does not name the row's id. The section is the heading's section, or the
  paragraph or list item an inline anchor labels.
- **Converted in this commit:** bug-400, bug-407 and bug-408 →
  `[[task-H1.c-composition-and-detection#early-look-c3]]`; bug-410 →
  `[[agent-brief-fix-bsdpass-l369#amendments]]`.

{#rule-body}

## bug-412 {#bug-412}

`_table_rows` reset its header at any non-table line. `workflow/bug_registry.md`'s
convention comment (lines 88-97) therefore hid every row after bug-074 from
fixed-is-reachable (R162). Now `_table_rows(..., row_id=)` keeps the header across non-table
lines, and `registry_rows` is the one reader of the registry's cells (fixed-is-reachable,
handoff-ac). `_registry_ids` (registry-row, never-red) stays a header-free line read: it
never had the defect, and a header-bound reader would lose every id in a project whose
registry header differs. never-red's stop at the fix-0900-b2 merge was not this defect: at the
range tip the reason is `_COMPOSED_NO_COMMIT_MSG`, an `ast.Name` the check cannot read (the
same stop from `git archive 1ff29294 src` and from this branch). fixed-is-reachable still
judges only rows that newly read `fixed`, so no old row blocks a commit. The replay is
[[instruction-check-replay#handoff]]. {#bug-412-body}

## bug-418 {#bug-418}

seen-failing (R057) now reads each naming line's error and fails a test whose every naming
line gives none, judged by the E text's first word (`none`, `n/a`, `nothing`, `passes`, a
dash, empty), so prose after it ("E none: a transition guard ..., passes at the base by
design", 89078c41) does not count. The exception is a line that names a mutant, a hex token
that is a commit of the repo judged, and a `.log` present under `workflow/review-output/` at
the commit judged. Both were folded after bsd-0900's confirm of B3 (NO-GO at `957dcb2e`), test
first at `a156fddd`. A renamed or xfail entry keeps its own
pass. The tdd pack's `seen-failing.md` text does not state the mutant exception; that file is
in H1.c3's set, so it is a question to the lead, not an edit here. {#bug-418-body}

## Self-audit {#self-audit}

```
## Self-audit
1 real:     staged clone state, rmx rules builtin handoff-ac -> exit 0 (4 linked rows); every row judged as new -> 37 would fail (36 no link, bug-136's rider section names no bug-136)
2 wiring:   test_builtin[handoff-ac/*] enters via the generated commit-msg hook -> rmx rules check -> rmx rules builtin
3 census:   grep _table_rows / bug-\d+ readers in checks.py -> 3 registry sites (fixed-is-reachable, _registry_ids, handoff-ac); covered: all via registry_rows; OPEN.md readers (open-findings, handoff-ac) keep _table_rows (one table)
4 bound:    git calls bounded by GIT_CALL_TIMEOUT_S; one git grep + one show per link; worst case = the runner's 60 s check timeout
5 busy:     N/A: no daemon or store call (builtin over git state)
6 guard:    handoff-ac fires on an added/changed hand-off row with no link, a dead link, or an AC that omits the id; tests test_builtin[handoff-ac/registry-prose-handoff|registry-link-omits-the-row|registry-link-unresolved|open-md-handed-off-no-link]
7 loud:     forced unknown builtin -> exit 1, stderr "rules builtin nope: no builtin check 'nope'"
8 handoff:  untouched open rows that read as hand-offs with no AC -> the lead (replay #handoff-check); seen-failing.md text -> the lead (H1.c3's set)
9 measure:  none: no performance number
10 power:   test_builtin[handoff-ac/registry-prose-handoff] fails at f5653748: E "M10: handoff-ac/registry-prose-handoff was let through (exit 0)" (and registry-link-omits-the-row, registry-link-unresolved, open-md-handed-off-no-link, fixed-is-reachable/sha-not-ancestor-after-a-comment the same; test_first_checks_table[handoff-ac] E "#checks: ...handoff-ac.md does not exist"); test_builtin[seen-failing/test-named-e-none] and [...-in-table-row-e-dash] fail at 5df55176: E "M10: ... was let through (exit 0)"; never-red's two cases pass at base too (never-red was not broken); must-fail: the omitting case's #files section names bug-001 outside the AC
```

{#self-audit-body}
