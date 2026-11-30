---
gmd: "0.1"
id: impl-fix-handoff-check
title: "fix-handoff-check: bug-410's handoff-ac check, and bug-412's one registry reader"
tags: [implementation-summary, checks, hand-off, registry, bug-410, bug-412]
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
  cell matches the phrase list (`owner`, `fold into`, `handed to` / `hand off to`,
  `<x>'s area`). An OPEN.md row whose level reads `handed off` (the column value that already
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
lines, and `registry_rows` is the one registry reader: fixed-is-reachable, `_registry_ids`
(registry-row, never-red) and handoff-ac all use it. fixed-is-reachable still judges only
rows that newly read `fixed`, so no old row blocks a commit. The over-master survey is in the
lead's report. {#bug-412-body}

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
8 handoff:  37 untouched rows read as hand-offs with no AC -> the lead (listed in the report); cli.py help line vs the 29.5 move -> the lead
9 measure:  none: no performance number
10 power:   test_builtin[handoff-ac/registry-prose-handoff] fails at f5653748 (no such check; let through); must-fail: the omitting case's #files section names bug-001 outside the AC
```

{#self-audit-body}
