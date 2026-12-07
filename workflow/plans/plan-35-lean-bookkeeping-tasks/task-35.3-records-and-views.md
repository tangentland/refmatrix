---
gmd: "0.1"
id: task-35.3-records-and-views
title: "Task 35.3: records and generated views: POP, open-findings and release rows as record files, their tables rendered, their readers on the records"
tags: [task, feature, gmd, plan-35, bookkeeping]
metadata:
  node_type: task
  status: drafting
  kind: feature
  plan: plan-35-lean-bookkeeping
  created: 2026-12-07
  updated: 2026-12-07
---

# Task 35.3: records and generated views {#root}

> Plan-35 task 35.3 · kind: feature (RED and GREEN apart) · rulings L523, L524, L534, L536 · on
> 35.0 (approved) · 0.94.0, built first · read at `0b56bc61` · status drafting (the lead approves).

rel: implements -> [[plan-35-lean-bookkeeping#tasks]]
rel: depends-on -> [[task-35.0-gmd-0-2#d2-attributes]]
rel: depends-on -> [[task-35.0-gmd-0-2#d5-views]]
rel: derives-from -> [[task-35.0-gmd-0-2#downstream]]
rel: derives-from -> [[ledger-rulings#rulings]]
rel: derives-from -> [[agent-brief-arch-353]]
rel: related-to -> [[2026-12-07-pattern-generated-config-ahead-of-runtime]]

**Why.** One state edit of POP row 6 today reads the 34,132 B POP (or a slice of it) so that
Edit may run, then replaces a 730-character cell by exact string. Closing a ch-bsd finding
deletes a row from `OPEN.md` (9,675 B, imported into every session) and appends it to
`CLOSED.md` (65,527 B). After 35.3 each is one `gmd attr set` on a record of about 1 KB plus one
`gmd view render`, and reads nothing into context. {#why}

## What the reading found {#found}

1. **The tables.** POP: queue 16 rows (9,895 B; state cells up to 730 characters), plans 26
   (9,138 B), standalone 9 (1,660 B), bug groups 13 (2,668 B, a catalog of the registry that row
   6b's triage re-placed), dormant 3. `OPEN.md` 15 rows, `CLOSED.md` 170: the 185 ids are unique
   and anchor-safe once lowercased, and 4 rows hold `\|`. `releases.md`: `#queue-releases` 4
   rows and `#proposed-1-0` 7 rows, disjoint; its L512 review and measurements tables index no
   records. {#found-tables}
2. **The readers** (35.0 `#found-readers`, confirmed):
   - `checks.builtin_pop_in_commit` reads paths only: the POP file in the commit's files, or the
     commit's own change to it against its first parent.
   - `checks.builtin_open_findings` reads `OPEN.md` at the commit through
     `_table_rows(text, "level")`, cells `id` and `level`.
   - `registry-row` and `fixed-is-reachable` read only `workflow/bug_registry.md`.
   - `scripts/checks/question-cell.sh` runs `bsd-tally.py` only when the commit's files match
     `workflow/bullshit/(OPEN|CLOSED)\.md`.
   - `scripts/bsd-tally.py` parses both tables by header: `id`, `level`, `question`, `prior`,
     `reach`, `class`, `outcome`.
   - `scripts/pop-drift.py` searches the POP's text for 7-12 character sha prefixes.
   - `brief._WORKFLOW_NODE_RE` skips nodes named `plan-of-plans…` and `bsd-…`.
   - `handoff.py` and `context.py` read no ledger content (a comment and a docstring; handoff
     runs pop-drift through `.claude/recall-checks/pop-drift`). No code reads `releases.md`.
   - `test_release_deploy_checklists_carry_their_rows` pins, among its literals in
     release-deploy's `#checklist-release`, `OPEN.md`, `CLOSED.md`, `bsd-tally.py` and
     `merge-base --is-ancestor`.
   {#found-readers}
3. **Who runs what.** The packaged checks run the deployed `rmx` (`run: 'rmx rules builtin …'`);
   `question-cell` and the lint gate run this checkout's scripts. {#found-runtime}
4. **Row ids were reused**: rows 2-5 and 1g each appear twice in `finished/work.md`, and row 6
   once beside today's live row 6. Archived rows are table text, so no record id collides with
   them. {#found-reuse}
5. **The `MEMORY.md` pattern** (`memory_index.py --check`) is a generator plus a compare. 35.0
   D5 puts that pair into lint (`stale-view`), which `scripts/lint-gmd.sh --strict` already runs
   over `workflow/`. 35.3 adds no generator and no gate step. {#found-pattern}

## D1. What moves, and the record {#d1-records}

| family | records | doc id | anchor |
|---|---|---|---|
| POP queue rows | `workflow/pop/queue/<row>.md` | `plan-of-plans/<row>` | `<row>` (`6c`) |
| POP plan rows | `workflow/pop/plans/<n>.md` | `plan-of-plans/plan-<n>` | `<n>` |
| POP standalone rows | `workflow/pop/standalone/<slug>.md` | `plan-of-plans/task-<slug>` | `<slug>` |
| release rows (both tables) | `workflow/pop/releases/<version>.md` | `plan-of-plans/release-<version>` | `<version>`, `row-7` |
| ch-bsd findings, open and closed | `workflow/bullshit/findings/<id>.md` | `bsd-finding/<id>` | `<id>` lowercased |

{#d1-table}

```markdown
---
gmd: "0.2"
id: plan-of-plans/6c
title: "POP row 6c: Cross-project leaks: verify, then clean up"
tags: [pop-row]
metadata:
  node_type: pop-row
---

# Cross-project leaks: verify, then clean up {#6c}

item: **Cross-project leaks: verify, then clean up** (the user, 2026-12-06: "…")
state: **audit done** ([[cross-project-leak-audit-2026-12-06]]); **next:** L3's cleanup
release: bug-584, bug-586 in 0.93.0; bug-585, 34.1 and G25 in 0.94.0
refs: bug-556, bug-582..586; L513, L516
```

- **One record per file**, its one heading (H1); frontmatter `gmd: "0.2"`, the id (Q3), a
  title, tags and `metadata.node_type` (`pop-row`, `release`, `bsd-finding`). A finding stays
  one record from open to closed (Q2).
- **Every cell is an attribute, verbatim.** The key is the header lowercased, any `(…)` and
  anything after ` / ` dropped, spaces as `-`: `what remains` → `what-remains`, `what it is` →
  `what-it-is`, `finding (one line)` → `finding`, `owner / next` → `owner`, `fixed by` →
  `fixed-by`. An empty cell is an absent key; `\|` is stored as `|` (the renderer escapes it).
- **The row id is not an attribute.** The POP's `#` is the anchor (`@anchor`); a finding's id is
  the heading text as written (`@title`), its anchor the lowercase. Other titles: the bold lead
  of `item`; `Plan <n>`; the task cell without `[[ ]]`; the release cell without `**`.
- **Prose after a blank line** is the record's body; no view shows it.
- **An id is never reused** from now on: lint's `duplicate-doc-id` over `workflow/`, `finished/`
  included, refuses one.
- **"The POP"** is `plan-of-plans.md` plus the records its views read. A row is cited
  `[[plan-of-plans/6c]]`; `[[plan-of-plans#queue]] row 6c` still resolves.
- **Stays as it is:** the POP's bug groups (Q1) and dormant tables, the three ledgers,
  `finished/`, and releases.md's review and measurements tables. **The bug registry is out of
  scope:** plan-35's 35.3 names POP, `OPEN.md` and release rows only. {#d1-body}

## D2. The views {#d2-views}

The four docs go to `gmd: "0.2"` and each table becomes a view (35.0 D5) in the section that
holds it now:

```markdown
plan-of-plans.md #queue, #plans, #standalone:
<!-- gmd:view from=pop/queue/ cols=@anchor,item,state,release,refs head="#,item,state,release,refs" sort=@anchor -->
<!-- gmd:view from=pop/plans/ cols=@anchor,plan,status,what-remains,where,evidence head="#,plan,status,what remains,where,evidence" sort=@anchor -->
<!-- gmd:view from=pop/standalone/ cols=task,status,what-it-is,where,evidence head="task,status,what it is,where,evidence" -->
bullshit/OPEN.md #root, bullshit/CLOSED.md #root:
<!-- gmd:view from=findings/ where=!outcome cols=@title,report,level,question,prior,reach,class,finding,consequence,owner,opened head="id,report,level,question,prior,reach,class,finding (one line),consequence,owner / next,opened" sort=opened -->
<!-- gmd:view from=findings/ where=outcome cols=@title,report,level,question,prior,reach,class,finding,outcome,evidence,closed head="id,report,level,question,prior,reach,class,finding (one line),outcome,evidence,closed" sort=closed -->
releases.md #queue-releases, #proposed-1-0:
<!-- gmd:view from=pop/releases/ where=state cols=release,holds,state,fixed-by head="release,holds,state,fixed by" -->
<!-- gmd:view from=pop/releases/ where=theme cols=release,theme,holds -->
```

- **Columns and labels at migration are today's**, so `_table_rows` and every reader of a
  rendered table see today's header (Q6).
- **Open or closed is one attribute**: `where=!outcome` and `where=outcome` over one directory
  (Q2). `OPEN.md` and `CLOSED.md` have only their H1, which owns the view; `#open-table` and the
  other paragraph anchors stay where they are.
- **Order:** POP rows by anchor, natural (`1, 1o, …, 7a, 29b, 35`; plans `2, 7, 8, 10, 13, …`),
  which needs `sort=@anchor` (Q7); findings by `opened` and `closed`; releases in file-name
  order (today's order; `row-7` sorts last). {#d2-body}

## D3. The edit of one row {#d3-edit}

| edit | today | after 35.3 |
|---|---|---|
| POP row state | Read the POP, exact-string Edit of the cell | `tools/gmd/gmd attr set workflow/pop/queue/6.md#6 state="…" && tools/gmd/gmd view render workflow/plan-of-plans.md`; commit both |
| new POP row | a table line | Write the record from the fenced template in the POP's `#rule-current-state`; render |
| row done, or only bugs left | text appended to `finished/work.md`, row deleted | `git mv` to `workflow/finished/pop/queue/` (id kept, links resolve), one line in `pop-finished.md`, render (Q4); its bugs into the release record's `holds` by `attr set` |
| new finding | a row in `OPEN.md` | Write `workflow/bullshit/findings/<id>.md`; render `OPEN.md` |
| close a finding | delete from `OPEN.md`, append to `CLOSED.md` | `attr set … outcome=upheld evidence="fixed <sha>" closed=<date>`; render both |
| release state; release shipped | Edit `releases.md`; move the row to `pop-finished` | `attr set` on `workflow/pop/releases/<v>.md`; render; shipped: `git mv` to `workflow/finished/pop/releases/` |

{#d3-table}

- **No auto-render** (35.0 left its Q8 to 35.3; Q5): the recipe chains the render, and a missed
  one is `stale-view` at the commit's `gmd-lint` check. A view region is never hand-edited; a
  merge conflict inside one is resolved by re-rendering.
- **Where the recipe is written:** the POP's `#rule-current-state` and `#rule-one-home`,
  `OPEN.md` `#rules`, `CLOSED.md` `#purpose`, `releases.md` `#moved`, ORCHESTRATION
  `#pop-truth` and `#reports`, release-deploy `#checklist-release` step 2 (keeping its four
  literals). Packaged templates stay as they are: a consumer without records edits tables.
  {#d3-body}

## D4. The readers and the checks {#d4-readers}

- **`pop-in-commit`** (`checks.py`, packaged; its unit text changes, `metadata.version` 1.1.0).
  "The POP is in it" when the commit's files (a merge: the range's) or the commit's own change
  against its first parent hold the POP file **or a file the POP's views read**. The sources come
  from the POP's own markers at the commit, else at its parent: each `from` path, relative to
  the POP's directory, with fenced lines skipped; a `/` path means the `*.md` files directly in
  it. A POP with no marker behaves exactly as today. The fix line says "stage the POP or the
  record you changed". A release record is not a POP source, as `releases.md` is not today.
- **`open-findings`: no change.** It reads `OPEN.md`'s rendered view at the commit. The same
  event's `gmd-lint` check refuses a view that differs from its records (strict `stale-view`), so
  the rows it reads are the records'. It is packaged and cannot load the vendored toolkit, and
  one renderer stays the only one.
- **`registry-row`, `fixed-is-reachable`: no change.** They read the registry, which stays a
  table; a record change neither triggers nor satisfies them. A finding's `fixed <sha>` at close
  is checked by no hook today and stays so (Q9).
- **`question-cell`** also fires on `workflow/bullshit/findings/*.md`; its unit text names the
  records.
- **`bsd-tally.py`** reads the records, not the rendered regions: the vendored
  `tools/gmd/lint.py`, loaded by path as `check-ledger-anchors.py` loads it, gives each view's
  selected records (`view_records`, Q8). `--open` and `--closed` still name the two view docs.
  Open is membership in `OPEN.md`'s view; closed is the record's `outcome`. `_src` and every
  error name `findings/<id>.md:<line>`. A doc with no view is an error naming it: one reader, no
  table fallback. The rendered columns are then the lead's to trim (Q6).
- **`pop-drift.py`**: "named in the POP" means named in the POP file or in any file its views
  read (`view_sources`, Q8), so a sha in a record's `refs` or body counts. A toolkit that cannot
  load is exit 1, `cannot run`, never a narrower search.
- **`brief.py`: no change.** Every record id begins `plan-of-plans/` or `bsd-`, which
  `_WORKFLOW_NODE_RE` already skips (guard G3).
- **`handoff.py`, `context.py`: no change**; they read no ledger content.
- `.claude/rmx-instructions.json` is regenerated for the two unit texts (`install-hooks --check`
  clean). {#d4-body}

## D5. The migration {#d5-migration}

`scripts/records-migrate.py` (stdlib, plus the vendored linter loaded by path) converts the
seven tables of D1 once, by a per-table map in the script.

- It builds every record and the four view docs in a scratch copy, renders each view with
  35.0's renderer, and compares each view's rows with the table it replaces as a multiset of
  cell tuples. Any difference, a duplicate id, two ids equal once lowercased, or a row whose cell
  count differs from its header: exit 1 naming the table and row, nothing written to the repo.
- Equal: it writes the records and the four docs and prints `<table>: N rows -> N records`.
  `--dry-run` writes nothing.
- The four docs' rule text (D3) and their `gmd: "0.2"` ride the same commit; `lint-gmd.sh`
  exits 0 after it.
- It stays, its docstring naming this one use; a consumer (H1.f) can run it on its own POP.
  {#d5-body}

## What 35.3 needs from 35.0 {#needs}

Two amendments to 35.0's slice C, upstream first (35.0 D6), each one RED row there (Q7, Q8):

1. `sort` and `where` accept the pseudo-keys `@anchor` and `@title`.
2. `lint.py` exposes `view_sources(path) -> list[Path]` and `view_records(path)`, a list of
   (params, records) per view, each record its attributes plus `@anchor`, `@title`, `@ref`,
   `@path` and `@line`, after `where` and `sort`: the code `stale-view` renders with.

One reading 35.3 relies on, to state in SPEC §10a: a view belongs to its nearest heading, so
`#plans` and its subsection `#standalone` each own one.

If they are not folded in, 35.3's GREEN makes them by the same upstream-first path. 35.3 needs
nothing from 35.4. {#needs-body}

## Files {#files}

- **New:** `scripts/records-migrate.py`; 247 records (16 + 26 + 9 + 11 + 185).
- **Changed:** `src/refmatrix/checks.py`, `src/refmatrix/templates/checks/pop-in-commit.md`,
  `scripts/bsd-tally.py`, `scripts/pop-drift.py`, `scripts/checks/question-cell.sh`,
  `.claude/checks/question-cell.md`, `.claude/rmx-instructions.json`; the four view docs,
  `workflow/ORCHESTRATION.md`, `.claude/skills/release-deploy/SKILL.md`,
  `workflow/finished/pop-finished.md`.
- **Tests:** new `tests/test_bookkeeping_records.py`; `tests/test_instruction_checks.py` (`_AC7`
  cases, `_CHECK_VERSION`, `_copy_local_check` for `question-cell`);
  `tests/test_memory_brief_cli.py` (G3).
- **Not changed:** `handoff.py`, `context.py`, `brief.py`, `open-findings`, `registry-row`,
  `fixed-is-reachable`, `workflow/bug_registry.md`, `tools/gmd/` (when Q8 = a), `store.py`,
  `daemon.py`, `verbs.py`. {#files-body}

## RED tests {#red}

Through the entry points: the migration's CLI, the generated `commit-msg` hook in a sandbox
repo (`test_instruction_checks.py`'s harness), and `bsd-tally.py` and `pop-drift.py` run as
scripts on a scratch tree that carries `tools/gmd/`. Views are written by `tools/gmd/gmd view
render`, never by hand. The E lines are at HEAD with 35.0 merged. A test that reads the real tree
carries `repo_guard`.

| # | test | asserts | E at HEAD |
|---|---|---|---|
| R1 | `test_bookkeeping_records.py::test_migration_writes_one_record_per_row` [the seven tables as fixtures of verbatim real rows: the 4 `\|` rows, an uppercase id, bold items, an empty cell, wikilinks and inline code in cells] | one record per row at D1's path, id and anchor; `lint.py --strict` clean on every record and view doc; each view's rows equal its table's as a multiset of cell tuples; a second run is a no-op | `can't open file '…/scripts/records-migrate.py'` |
| R2 | `…::test_migration_refuses_a_lossy_table` [a duplicate id; ids equal once lowercased; a row with an extra cell] | exit 1 naming the table and row; the scratch tree's bytes unchanged | as R1 |
| R3 | `test_instruction_checks.py::test_check_states` [`pop-in-commit/plan-status-with-pop-record`, `merge-with-pop-record`, `pop-record-in-merge-commit-itself`, `view-reads-another-dir`] | the hook lets the commit through: the POP's view reads `pop/queue/` (the last case `rows/`) and the commit carries only a record there | `<case>: pop-in-commit failed on its passing state` |
| R4 | `…::test_check_states` [`question-cell/finding-record-without-question`] | a commit carrying only a findings record whose BULLSHIT `question` is absent is stopped, naming the record | `<case>: the stop does not name question-cell` |
| R5 | `test_bookkeeping_records.py::test_bsd_tally_reads_the_records` [a stale region whose record has its question and whose region shows `-`; the reverse; a closed record] | exit 0 on the first; exit 1 naming `findings/<id>.md` on the second; the closed record counts as upheld | exit 1, `… OPEN.md:<n>: BULLSHIT-level row has question '-'` |
| R6 | `…::test_pop_drift_counts_a_sha_in_a_record` [a clone head named only in a record's `refs`; one named nowhere] | no line for the first; `POP behind <agent>` for the second | `POP behind agent-x: …` for the first |
| R7 | `…::test_real_views_serve_their_readers` (repo_guard) [the real tree; planted: `OPEN.md`'s view without `level`] | the POP's `#queue`, `#plans` and `#standalone`, `OPEN.md`, `CLOSED.md` and the two release sections each hold one view; `OPEN.md`'s `head` has `id` and `level`; `bsd-tally.py` exits 0 on the real tree; the planted case fails | `plan-of-plans#queue holds no gmd:view` |

{#red-table}

## Guards and mutants {#mutants}

- **Guards that pass at HEAD:**
  - G1 `pop-in-commit/plan-status-with-unread-md` stops the commit: a `.md` under `workflow/`
    that no view reads does not count.
  - G2 `open-findings/records-release-names-nothing` stops, and
    `records-release-rules-the-row` passes, with `OPEN.md` a rendered view over records.
  - G3 in `test_memory_brief_cli.py`: a `contradicts` edge between `plan-of-plans/6c#6c` and
    `bsd-finding/x#x` is skipped as `workflow_authored`.
  - The existing POP cases (a POP with no view) keep their verdicts.
- **Mutants GREEN kills:**
  1. any `workflow/` markdown counts as the POP (G1);
  2. `workflow/pop/` hardcoded instead of the view's `from` (R3, `view-reads-another-dir`);
  3. the merge commit's own record change ignored (R3);
  4. bsd-tally reads the rendered region (R5);
  5. bsd-tally reads the directory and ignores `where`, so a closed record counts as open (R5);
  6. question-cell's path match misses the records (R4);
  7. pop-drift reads only the POP file (R6);
  8. `\|` stored escaped (R1);
  9. the finding title lowercased (R1; G2 then misses `i1g-early-B1`);
  10. the migration writes on a lossy table (R2).
- **Live check** (GREEN, in its clone, on copies): `records-migrate.py --dry-run` on the real
  tree prints 16, 26, 9, 4 + 7, 15 and 170; `bsd-tally.py` output byte-identical before and
  after the migration; `pop-drift.py` lines identical; `lint-gmd.sh` wall time before and after;
  the bytes a POP row-6 state edit reads and writes, before (34,132 B read) and after.
  {#mutants-body}

## Risks {#risks}

1. **A record edited, its view not rendered.** `stale-view` stops the commit in the dev tree;
   in a clone the PostToolUse leg reports it after the commit.
2. **Partial staging.** The gate lints the working tree (i1e-r1-M1), so a commit can carry a
   stale view that the tree has already re-rendered, and `open-findings` reads the staged rows.
   This is today's under-match; the recipe renders before staging.
3. **The deployed `rmx` lags the data** (0930-CF1's mechanism). Between the merge and 0.94.0's
   deploy, the deployed `pop-in-commit` counts only the POP file. A gated commit that changes
   only an attribute no view shows is stopped (loudly) until the deploy; a render puts the POP
   in the commit whenever a shown cell changes. The deployed ingest reads 0.2 records as 0.1
   bodies until 35.0 deploys (`parse_gmd` stores the version, refuses none). Q9 picks the timing.
4. **247 new docs in one sync** of the dev tree's store after the merge: a normal watcher sync,
   not surgery; the merge note names it.
5. **Lint time** grows with 247 docs and seven renders; the live check measures it.
6. **A 0.2 bump can read prose as attributes** in the four docs; R1's lint and R7 on the real
   tree catch an `attr-block-run-on` or a stray block.
7. **The 35.0 amendments refused** put them on 35.3's GREEN upstream first, which can stall on
   the lead's re-vendor step (35.0 risk 4).

Each decision was checked against these risks; none contradicts them. {#risks-body}

## Questions {#questions}

- **Q1.** Which POP tables become records? **(a, rec)** queue, plans and standalone; the lead
  retires the bug-groups table (a registry catalog that 6b's triage replaced) as L539 and L541
  did; dormant stays a hand table. (b) queue only.
- **Q2.** Closed findings? **(a, rec)** all 185, open and closed, are records, and `OPEN.md` and
  `CLOSED.md` are two views split by `outcome`; (b) only open findings and those closed from now
  on, with `CLOSED.md`'s 170 rows kept as a hand table (bsd-tally then reads both forms).
- **Q3.** Doc ids? **(a, rec)** D1's (`plan-of-plans/…`, `bsd-finding/…`), which
  `_WORKFLOW_NODE_RE` already skips; (b) short ids such as `pop-6c`, with the regex amended.
- **Q4.** A finished POP or release row? **(a, rec)** `git mv` its record to
  `workflow/finished/pop/<kind>/` with its id kept, so links still resolve, plus one line in
  `pop-finished.md`; ids are never reused; (b) append its text to `finished/work.md` and delete
  the file, as today.
- **Q5.** Does a record edit re-render its views (35.0 Q8)? **(a, rec)** no new flag:
  `gmd attr set … && gmd view render <doc>`, with `stale-view` at the commit as the backstop;
  (b) `attr set --render VIEWDOC`.
- **Q6.** View columns? **(a, rec)** today's at migration, proven lossless; afterwards the lead
  trims `cols=` in a docs commit (suggested: queue `#, item (@title), state, release`; plans
  `#, plan, status, where`); (b) trimmed in the migration.
- **Q7.** Row order? **(a, rec)** amend 35.0 D5 so `sort` and `where` take `@anchor` and
  `@title`; (b) no amendment: file-name order (`29b` before `3`, plan `10` before `2`).
- **Q8.** The record API that bsd-tally and pop-drift load? **(a, rec)** folded into 35.0's
  slice C (`view_sources`, `view_records`, one RED row there); (b) 35.3's GREEN adds it, upstream
  first.
- **Q9.** When do the records land? **(a, rec)** in GREEN's merge, before 0.94.0 deploys
  (risk 3 accepted for that window); (b) after the deploy. A finding's `fixed <sha>`
  reachability stays unchecked (as today) and gets a bug row for a later change, not 35.3.
  {#questions-list}
