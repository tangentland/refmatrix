---
gmd: "0.1"
id: task-35.3-records-and-views
title: "Task 35.3: records and generated views: POP, open-findings and release rows as record files, their tables rendered, their readers on the records"
tags: [task, feature, gmd, plan-35, bookkeeping]
metadata:
  node_type: task
  status: approved
  kind: feature
  plan: plan-35-lean-bookkeeping
  created: 2026-12-07
  updated: 2026-12-07
---

# Task 35.3: records and generated views {#root}

> Plan-35 task 35.3 · kind: feature (RED and GREEN apart) · rulings L523, L524, L534, L536,
> L546, L550, L552 · on 35.0 (approved, amended by L546) · 0.94.0, built first · read at
> `0b56bc61`, rev-specs' gaps added at `e775278e` · status approved (L546).

rel: implements -> [[plan-35-lean-bookkeeping#tasks]]
rel: depends-on -> [[task-35.0-gmd-0-2#d2-attributes]]
rel: depends-on -> [[task-35.0-gmd-0-2#d5-views]]
rel: depends-on -> [[task-35.0-gmd-0-2#amend-l546]]
rel: derives-from -> [[task-35.0-gmd-0-2#downstream]]
rel: derives-from -> [[ledger-rulings#rulings]]
rel: derives-from -> [[agent-brief-arch-353]]
rel: related-to -> [[2026-12-07-pattern-generated-config-ahead-of-runtime]]
rel: related-to -> [[spec-gaps-2026-12-07#t353]]

**Why.** One state edit of POP row 6 today reads the 34,132 B POP (or a slice of it) so that
Edit may run, then replaces a 730-character cell by exact string. Closing a ch-bsd finding
deletes a row from `OPEN.md` (9,675 B, imported into every session) and appends it to
`CLOSED.md` (65,527 B). After 35.3 each is one `gmd attr set` on a record of about 1 KB plus a
render, and reads nothing into context. {#why}

## What the reading found {#found}

1. **The tables.** POP: queue 16 rows (9,895 B; state cells up to 730 characters), plans 26
   (9,138 B), standalone 9 (1,660 B), bug groups 13 (2,668 B, a catalog of the registry that row
   6b's triage re-placed), dormant 3. `OPEN.md` 15 rows, `CLOSED.md` 170: the 185 ids are unique
   and anchor-safe once lowercased, and 4 rows hold `\|`. `OPEN.md` is in `opened` order;
   `CLOSED.md` is in `closed` order but for one row. `releases.md`: `#queue-releases` 4 rows and
   `#proposed-1-0` 7 rows, disjoint; its L512 review and measurements tables index no records.
   {#found-tables}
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
   - `brief._WORKFLOW_NODE_RE` skips nodes named `plan-of-plans…`, `bsd-…` and a few other
     process prefixes; it does not match `pop/…` or `bullshit/…`.
   - `handoff.py` and `context.py` read no ledger content (a comment and a docstring; handoff
     runs pop-drift through `.claude/recall-checks/pop-drift`). No code reads `releases.md`.
   - `test_release_deploy_checklists_carry_their_rows` pins, among its literals in
     release-deploy's `#checklist-release`, `OPEN.md`, `CLOSED.md`, `bsd-tally.py` and
     `merge-base --is-ancestor`.
   {#found-readers}
3. **Who runs what.** The packaged checks run the deployed `rmx` (`run: 'rmx rules builtin …'`);
   `question-cell` and the lint gate run this checkout's scripts. `scripts/lint-gmd.sh` is called
   by the commit gate (`scripts/checks/gmd-lint.sh`), by `scripts/ptest.py`, by
   `tests/test_rule_docs_in_graph.py` on a gate tree, and by hand (D6 lists them).
   {#found-runtime}
4. **Row ids were reused**: rows 2-5 and 1g each appear twice in `finished/work.md`, and row 6
   once beside today's live row 6. Archived rows are table text, so no record id collides with
   them. {#found-reuse}
5. **The `MEMORY.md` pattern** (`memory_index.py --check`) is a generator plus a compare. 35.0
   D5 puts the compare into lint (`stale-view`), which `scripts/lint-gmd.sh --strict` already
   runs over `workflow/`; D6 below puts the generator into the same script's hand run.
   {#found-pattern}

## D1. What moves, and the record {#d1-records}

| family | records | doc id (Q305) | anchor |
|---|---|---|---|
| POP queue rows | `workflow/pop/queue/<row>.md` | `pop/queue/<row>` | `<row>` (`6c`) |
| POP plan rows | `workflow/pop/plans/<n>.md` | `pop/plans/<n>` | `<n>` |
| POP standalone rows | `workflow/pop/standalone/<slug>.md` | `pop/standalone/<slug>` | `<slug>` |
| release rows (both tables) | `workflow/pop/releases/<version>.md` | `pop/releases/<version>` | `<version>`, `row-7-releases` |
| ch-bsd findings, open and closed | `workflow/bullshit/findings/<id>.md` | `bullshit/findings/<id>` | `<id>` lowercased |

{#d1-table}

```markdown
---
gmd: "0.2"
id: pop/queue/6c
title: "POP row 6c: Cross-project leaks: verify, then clean up"
tags: [pop-row]
metadata:
  node_type: pop-row
---

# Cross-project leaks: verify, then clean up {#6c}

order: 110
item: **Cross-project leaks: verify, then clean up** (the user, 2026-12-06: "…")
state: **audit done** ([[cross-project-leak-audit-2026-12-06]]); **next:** L3's cleanup
release: bug-584, bug-586 in 0.93.0; bug-585, 34.1 and G25 in 0.94.0
refs: bug-556, bug-582..586; L513, L516
```

- **One record per file**, its one heading (H1); frontmatter `gmd: "0.2"`, the id, a title,
  tags and `metadata.node_type` (`pop-row`, `release`, `bsd-finding`). A finding stays one
  record from open to closed (Q304).
- **The id is the file's path under `workflow/`, without `.md`** (Q305: one subdirectory per
  kind, and the subdirectory is the id's namespace). A record archived under
  `workflow/finished/` keeps its id, and its path there mirrors it (Q306). The findings live
  beside `OPEN.md` and `CLOSED.md`, so their namespace is `bullshit/findings/`.
- **`order`** on every record: a gapped integer (10, 20, …) that the views sort by (Q309). The
  migration seeds it per records directory in document order (`pop/releases/`: the
  `#queue-releases` rows, then the `#proposed-1-0` rows; `bullshit/findings/`: `OPEN.md`'s rows,
  then `CLOSED.md`'s). A reshuffle is one `order` edit into a gap; when a gap runs out, the few
  records around it are renumbered by hand. No view shows `order` (Q308).
- **Every cell is an attribute, verbatim**, except the row-id cells named in the next item. The
  key is the header lowercased, any `(…)` and anything after ` / ` dropped, spaces as `-`:
  `what remains` → `what-remains`, `what it is` → `what-it-is`, `finding (one line)` →
  `finding`, `owner / next` → `owner`, `fixed by` → `fixed-by`. One key is renamed: the
  findings' `level` is stored as **`severity`**, because 35.0 D2 reserves `level` (the store's
  heading level); the views keep the column label `level` through `head=`
 . An empty cell is an absent key; `\|` is stored as `|` (the renderer
  escapes it).
- **Same-document links are made absolute.** A cell's `[[#x]]` names an anchor of the doc the
  table was in; in a record it would resolve against the record (`dangling-local`). The
  migration writes it as `[[<that doc's id>#x]]`: today nine POP cells (queue row 6b; plan rows
  7, 20, 25, 28 and 31; standalone `task-linked-readonly-store`) hold `[[#decisions]]`,
  `[[#post-mod]]`, `[[#plans]]`, `[[#queue-quiet]]` and `[[#queue-stale]]`, which become
  `[[plan-of-plans#…]]`; `OPEN.md`, `CLOSED.md` and `releases.md` have none. The view then shows
  the absolute link, which resolves to the same anchor; the migration's comparison applies the
  same rewrite to the table's cell (D5). {#d1-local-links}
- **The row-id cell, per table.** The anchor (also the file name and the id's last part) and
  the heading text come from it:
  - queue and plans: the `#` cell is **not** an attribute; it is the anchor (`6c`, `33`), shown
    by `@anchor`. The title is the bold lead of `item` (else the anchor), and `Plan <n>`;
  - findings: the `id` cell is **not** an attribute; it is the heading text as written, shown by
    `@title`, and its lowercase is the anchor;
  - standalone: the `task` cell **is** an attribute, kept verbatim (`[[task-dq1-…]] (G22)`), so
    the view shows it unchanged. The anchor is the doc id the cell links with a leading `task-`
    dropped (`[[task-agent-start-context]]` → `agent-start-context`), else the cell slugged
    (`G32, the m1 r2-lite confirm` → `g32-the-m1-r2-lite-confirm`). The title is the cell
    without `[[ ]]`;
  - releases: the `release` cell **is** an attribute, kept verbatim (`**0.94.0**`). The anchor
    is that cell without `**`, slugged (`0.94.0`, `0.99.1-0.99.3`, `Row 7's releases` →
    `row-7-releases`); the title is the cell without `**`.

  To slug: lowercase; drop inline-code marks; drop `'s` at the end of a word; write each run of
  characters outside `[a-z0-9.]` as `-`; trim `-` at both ends. A derived anchor that does not
  match lint's id pattern is refused by the migration (R2). {#d1-row-id}
- **Prose after a blank line** is the record's body; no view shows it.
- **An id is never reused** from now on: lint's `duplicate-doc-id` over `workflow/`, `finished/`
  included, refuses one.
- **"The POP"** is `plan-of-plans.md` plus the records its views read. A row is cited
  `[[pop/queue/6c]]`; `[[plan-of-plans#queue]] row 6c` still resolves.
- **Records are cited only by their full id.** Stems repeat by design (`7.md` and `35.md` are in
  both `pop/queue/` and `pop/plans/`). A stem-only ref to a shared stem is lint's
  `ambiguous-stem` (a strict failure) and is refused by 1s / 35.4's resolver (step 3, two
  matches: ambiguous). A record stem never shadows another doc: the resolver's step 1 and lint
  match a literal id first, and the standalone slug drops `task-` so no record stem equals a
  task spec's id. The migration's final `lint-gmd.sh --check` on the real tree catches a stem-only
  ref that the new stems made ambiguous. {#d1-stems}
- **Stays as it is:** the POP's dormant table, the three ledgers, `finished/`, and
  releases.md's review and measurements tables. The lead retires the POP's bug-groups table as
  L539 and L541 did (Q303). **The bug registry is out of scope:** plan-35's 35.3 names POP,
  `OPEN.md` and release rows only. {#d1-body}

## D2. The views {#d2-views}

The four docs go to `gmd: "0.2"` and each table becomes a view (35.0 D5) in the section that
holds it now:

```markdown
plan-of-plans.md #queue, #plans, #standalone:
<!-- gmd:view from=pop/queue/ cols=@anchor,item,state,release,refs head="#,item,state,release,refs" sort=order,@anchor -->
<!-- gmd:view from=pop/plans/ cols=@anchor,plan,status,what-remains,where,evidence head="#,plan,status,what remains,where,evidence" sort=order,@anchor -->
<!-- gmd:view from=pop/standalone/ cols=task,status,what-it-is,where,evidence head="task,status,what it is,where,evidence" sort=order,@anchor -->
bullshit/OPEN.md #root, bullshit/CLOSED.md #root:
<!-- gmd:view from=findings/ where=!outcome cols=@title,report,severity,question,prior,reach,class,finding,consequence,owner,opened head="id,report,level,question,prior,reach,class,finding (one line),consequence,owner / next,opened" sort=opened,order,@anchor -->
<!-- gmd:view from=findings/ where=outcome cols=@title,report,severity,question,prior,reach,class,finding,outcome,evidence,closed head="id,report,level,question,prior,reach,class,finding (one line),outcome,evidence,closed" sort=closed,order,@anchor -->
releases.md #queue-releases, #proposed-1-0:
<!-- gmd:view from=pop/releases/ where=state cols=release,holds,state,fixed-by head="release,holds,state,fixed by" sort=order,@anchor -->
<!-- gmd:view from=pop/releases/ where=theme;!state cols=release,theme,holds sort=order,@anchor -->
```

- **Columns and labels at migration are today's** (Q308), so `_table_rows` and every reader of
  a rendered table see today's header. The lead trims `cols=` afterwards in a docs commit.
- **Order** (Q309): POP and release views sort `order,@anchor`, so they render in today's row
  order and a reshuffle is one record edit; the anchor breaks a tie, naturally (35.0
  `#amend-sort`). The findings views put the date first (`opened` or `closed`, then `order`),
  because the ledger is in date order by rule: opening or closing a finding then needs no
  `order` lookup, and `order` still reshuffles within a day.
- **Open or closed is one attribute**: `where=!outcome` and `where=outcome` over one directory
  (Q304). `OPEN.md` and `CLOSED.md` have only their H1, which owns the view; `#open-table` and
  the other paragraph anchors stay where they are.
- **Queued or proposed is one attribute too.** The queued view reads `where=state`, the proposed
  view `where=theme;!state`, so each release is in exactly one: a proposed release that gets a
  `state` leaves the proposed view and joins the queued one, keeping its `theme` (D3's
  promotion row). At migration no proposed row has a state, so both views equal their tables.
- **`level` is shown, `severity` is stored**: the findings views render the `severity`
  attribute under the label `level`, so `checks._table_rows(text, "level")` and every reader of
  the rendered table see today's header. {#d2-body}

## D3. The edit of one row {#d3-edit}

| edit | today | after 35.3 |
|---|---|---|
| POP row state | Read the POP, exact-string Edit of the cell | `tools/gmd/gmd attr set workflow/pop/queue/6.md#6 state="…"`, then `./scripts/lint-gmd.sh` (renders the stale view, then checks; D6) or `tools/gmd/gmd view render workflow/plan-of-plans.md`; commit both |
| reshuffle | move a table line | `attr set …#6 order=15`; render |
| new POP row | a table line | Write the record from the fenced template in the POP's `#rule-current-state`, with an `order` in the gap it goes to (`grep -H '^order:' workflow/pop/queue/*.md` lists them); render |
| row done, or only bugs left | text appended to `finished/work.md`, row deleted | `git mv` to `workflow/finished/pop/queue/` (id kept, links resolve), one line in `pop-finished.md`, render (Q306); its bugs into the release record's `holds` by `attr set` |
| new finding | a row in `OPEN.md` | Write `workflow/bullshit/findings/<id>.md` (`order: 10`); render |
| close a finding | delete from `OPEN.md`, append to `CLOSED.md` | `attr set … outcome=upheld evidence="fixed <sha>" closed=<date>`; render |
| release state; release shipped | Edit `releases.md`; move the row to `pop-finished` | `attr set` on `workflow/pop/releases/<v>.md`; render; shipped: `git mv` to `workflow/finished/pop/releases/` |
| a proposed release becomes the next one | move its row from `#proposed-1-0` to `#queue-releases`, rewriting its cells | `attr set workflow/pop/releases/<v>.md#<v> state="queued" fixed-by="…"` (and `holds` if it changes); render: it leaves the proposed view (`!state`) and joins the queued view |

{#d3-table}

- **No `--render` flag** (Q307): the render is `lint-gmd.sh`'s hand run (D6), or one
  `gmd view render`. A missed render is `stale-view` at the commit's check-only gate. A view
  region is never hand-edited; a merge conflict inside one is resolved by re-rendering.
- **Where the recipe is written** (GREEN's hand edits, in the migration commit):
  - the POP's `#rule-current-state`: a row is its record under `workflow/pop/<kind>/`, its state
    the record's `state`; the edit and render recipe; `order` and how to place a row; a fenced
    record template;
  - the POP's `#rule-one-home`: a row is cited `[[pop/queue/<row>]]`; the POP's lead paragraph:
    a finished row's record moves by `git mv` (Q306) instead of being appended;
  - `OPEN.md` `#rules`: a finding is a record under `findings/`, added by writing it; it leaves
    the open view only with `outcome`, `evidence` (a fix sha reachable from `master`, or an
    L-row) and `closed`; the `question`, `prior`, `reach` and `class` rules stand, as
    attributes;
  - `CLOSED.md` `#purpose`: its rows are the records with an `outcome`; nothing is appended by
    hand;
  - `releases.md` `#moved`: a shipped release's record moves by `git mv`;
  - ORCHESTRATION `#pop-truth` (the POP row is its record) and `#reports` (a finding is opened
    and closed as a record);
  - release-deploy `#checklist-release` step 2: walk `OPEN.md`'s view, close by `attr set`,
    keeping its four literals;
  - `pop-finished.md`: a `#kinds` table row (kind "POP and release records"; file
    `pop/<kind>/`; what goes there "a finished queue, plan or standalone row, or a shipped
    release: its record moved whole by `git mv`, id kept"), and per archived record one
    `#entries` line appended at the end, `- [[<id>]] — <title>, finished <YYYY-MM-DD>` (for a
    release, `shipped`);
  - `.claude/agents/ch-bsd.local.md` (line 96) and `.claude/skills/ch-bsd-local/SKILL.md`
    (line 102): "the lead copies them into the `question`, `prior`, `reach` and `class` columns
    of `OPEN.md` / `CLOSED.md`" becomes "the lead writes them as the `question`, `prior`,
    `reach` and `class` attributes of the finding's record (`workflow/bullshit/findings/`),
    which `OPEN.md` / `CLOSED.md` render", keeping the words `OPEN.md`, `CLOSED.md` and
    `bsd-tally.py`.

  `.claude/skills/bsd-pass/SKILL.md` (line 118, "opens an `OPEN.md` row at level
  `CLASS-FIX`") stays: it is the installed copy of a packaged skill, drift-checked against its
  render (`test_repo_instruction_artifacts_match_their_render`), and its words stay true (a row
  of `OPEN.md`'s view). The lead, who opens CLASS-FIX rows, reads how in `OPEN.md` `#rules`,
  which every session imports. A hand edit inside a view region is overwritten by the next hand
  render (risk 8).

  Packaged templates stay as they are: a consumer without records edits tables. {#d3-body}

## D4. The readers and the checks {#d4-readers}

- **`pop-in-commit`** (`checks.py`, packaged; its unit text changes, `metadata.version` 1.1.0).
  "The POP is in it" when the commit's files (a merge: the range's) or the commit's own change
  against its first parent hold the POP file **or a file the POP's views read**. The sources come
  from the POP's own markers at the commit, else at its parent: each `from` path, relative to
  the POP's directory, with fenced lines skipped; a `/` path means the `*.md` files directly in
  it. A POP with no marker behaves exactly as today. The fix line says "stage the POP or the
  record you changed". A release record is not a POP source, as `releases.md` is not today.
  - **Interface:** `checks.pop_sources(pop_text) -> list[str]`, repo-relative, a directory
    ending in `/`. Marker params follow SPEC §3's grammar (`k=v`, `k="v w"`); `from` is split on
    `,`, joined to the POP's directory and normalized. A path that leaves the repo, or a marker
    with no `from`, adds nothing (lint reports it as `view-source-outside` or
    `view-bad-param`). R10 holds it equal to `lint.view_sources`.
  - **The commit's own change:** `git diff --name-only -z --no-renames <parent> <commit>`
    (while the commit is being made, `--cached` against `HEAD`), limited to the POP and its
    sources. `--no-renames`, as every other diff in `checks.py` passes it, makes the finishing
    `git mv workflow/pop/queue/6c.md workflow/finished/pop/queue/6c.md` list the deleted source
    path too; with rename detection only the destination, which no view reads, would show (R3's
    `pop-record-archived-by-git-mv`).
- **`open-findings`: no change.** It reads `OPEN.md`'s rendered view at the commit. The same
  event's `gmd-lint` check refuses a view that differs from its records (strict `stale-view`), so
  the rows it reads are the records'. It is packaged and cannot load the vendored toolkit, and
  one renderer stays the only one.
- **`registry-row`, `fixed-is-reachable`: no change.** They read the registry, which stays a
  table; a record change neither triggers nor satisfies them. A finding's `fixed <sha>` at close
  is checked by no hook today and stays so: extending `fixed-is-reachable` is not 35.3's.
- **`question-cell`** also fires on `workflow/bullshit/findings/*.md`; its unit text names the
  records.
- **`bsd-tally.py`** reads the records, not the rendered regions: the vendored
  `tools/gmd/lint.py`, loaded by path as `check-ledger-anchors.py` loads it, gives each view's
  selected records (`view_records`, 35.0 `#amend-api`). `--open` and `--closed` still name the
  two view docs. Open is membership in `OPEN.md`'s view; closed is the record's `outcome`. Each
  record becomes the row dict the tally already uses: `id` from `@title`, `level` from
  `severity`, the other keys as stored. `_src` and every error name `findings/<id>.md:<line>`. A
  doc with no view is an error naming it: one reader, no table fallback.
- **`pop-drift.py`**: "named in the POP" means named in the POP file or in any file its views
  read (`view_sources`), so a sha in a record's `refs` or body counts. A toolkit that cannot
  load is exit 1, `cannot run`, never a narrower search. A source file that cannot be read is
  one `POP drift: cannot read <file>: <error>` line, never a silent skip. **Its time bound:** it
  runs as a recall check inside SessionStart, at most 3 s a check and 5 s for the set
  (`handoff.py` `RECALL_CHECK_TIMEOUT_S`, `RECALL_CHECKS_BUDGET_S`); a run past 3 s is a
  `cannot run`-style anomaly in every compact handoff. Loading `lint.py` and parsing the POP and
  its 51 records must stay well inside that; the live check times it.
- **`brief.py`** (Q305): `_WORKFLOW_NODE_RE` gains `^(pop|bullshit)/`, so a `contradicts` edge
  on a record node is skipped as workflow-authored, like the `plan-of-plans` and `bsd-` nodes;
  the `/` keeps a corpus name such as `popcorn-notes` reported (G3).
- **`handoff.py`, `context.py`: no change**; they read no ledger content.
- **`.claude/rmx-instructions.json`** is regenerated for the two unit texts the way earlier
  builders did (I1.c, 24.7): under `.venv-eval/bin/python`, with a throwaway `HOME`, the clone's
  `hooks.render_artifacts` plus `_install_artifacts` (what `install-hooks --apply` runs), keeping
  only that file and its sidecar; `hooks.check_artifacts(<clone>)` then returns True, which is
  what `test_repo_instruction_artifacts_match_their_render` asserts. No `rmx` binary runs: the
  deployed one would compile pop-in-commit's 1.0.0 text from its own templates, and the dev one
  must not run against a live store.
  - **Until 0.94.0 deploys** the committed table holds pop-in-commit 1.1.0 while the deployed
    `rmx` renders 1.0.0, so the deployed `install-hooks --check` reports that unit as drift: the
    window every packaged-unit change has had, closed by the deploy checklist's
    `install-hooks --apply`. The text then promises records to a deployed check that does not
    read them yet (risk 3).
  - **CF2** ([[task-cf2-generated-config-ahead-of-runtime]], as read at `e775278e`) refuses a
    compiled unit only for a missing runtime capability (`cli-command`: a subcommand or verb the
    deployed `rmx` lacks; `tool-unserved`; `runtime-unknown`). pop-in-commit's `run:` is `rmx
    rules builtin pop-in-commit`, which the deployed `rmx` has, so CF2's check has nothing to
    refuse; question-cell's `run:` is this checkout's script. {#d4-body}

## D5. The migration {#d5-migration}

`scripts/records-migrate.py` (stdlib, plus the vendored linter loaded by path) converts the
seven tables of D1 once, by a per-table map in the script.

- It builds every record (with its seeded `order`) and the four view docs in a scratch copy,
  renders each view with 35.0's renderer, and compares each view's rows with the table it
  replaces, **in order**, as cell tuples. The expected cells are the table's after D1's one
  rewrite (`[[#x]]` → `[[<doc id>#x]]`); no other difference is allowed. For the two findings
  views the expected order is the table's, stably sorted by the view's date; today that moves
  one `CLOSED.md` row, which the script prints as `moved: <id>`.
- Any other difference, a duplicate id, two ids equal once lowercased, or a row whose cell
  count differs from its header: exit 1 naming the table and row, nothing written to the repo.
- Equal: it writes the records and the four docs and prints `<table>: N rows -> N records`.
  `--dry-run` writes nothing.
- **Interface:** `python3 scripts/records-migrate.py [--root DIR] [--dry-run]`; `--root` is the
  checkout to migrate (default: the script's repo; the tests pass a scratch checkout). Exit 0
  migrated or dry run, 1 refused (above), 2 an invocation error or a missing input (a view doc,
  the vendored linter), named.
- **What it writes:** the record files, and in each of the four docs only the replaced table
  (now a marker, its rendered region and the end marker; the prose and paragraph anchors around
  it stay) and the `gmd:` line. The rule text (D3) is GREEN's hand edit, in its code commits;
  `lint-gmd.sh --check` exits 0 after the migration.
- **A second run** skips each table whose section already holds its view (`<table>: already a
  view`) and exits 0 when every table was skipped, so re-running a migrated tree is a no-op
  (R1). A section that holds neither its table nor its view is exit 1, named.
- It stays, its docstring naming this one use; a consumer (H1.f) can run it on its own POP.

**When the data moves** (Q311: in GREEN's merge). The lead and other 0.94.0 tasks (6b's groups,
26.5, CF2, 33.x) edit POP rows, `OPEN.md` and `releases.md` while GREEN builds, so a migration
made at GREEN's base is stale at the merge. {#d5-timing}

- **GREEN's last commit is the migration alone**: the script's output on its branch (the records,
  the four docs' tables replaced, their `gmd:` lines), nothing else. Its tests and live check
  run on that data.
- **At the merge the lead does not merge that commit.** The lead merges the commit before it
  (`git merge --no-ff <branch>~1`: the code, the tests and the rule text), then runs
  `python3 scripts/records-migrate.py` on `master` and commits its output, so every row edit
  that landed while GREEN built is migrated from the tables as they stand. `lint-gmd.sh
  --check` and the branch's own tests then run at that commit. The POP row and the merge note
  name both commits.
- **A branch that edited one of the seven tables and merges after the migration** conflicts in
  the view region, or brings back a stale region. The lead keeps `master`'s region, redoes the
  branch's row change as an `attr set` on the record, and renders. Before the migration commit,
  the lead lists the open branches that touched the four docs (`git diff --name-only
  master...<branch> -- <the four docs>` over the registered clones) and names them in the merge
  note. Branches rarely edit these tables: the lead writes the POP, `OPEN.md` and `releases.md`
  at merge time. {#d5-body}

## D6. `lint-gmd.sh` renders by hand, the gate only checks {#d6-lint}

Q307: run by hand, `scripts/lint-gmd.sh` renders every stale view in place and then checks; the
commit-time gate stays check-only, so a commit never rewrites a file.

- **Render mode** (the default): a first step runs
  `python3 tools/gmd/section.py view render CLAUDE.md docs/ workflow/ eval/
  .claude/PROJECT_PROFILE.md` (35.0 `#amend-render`: only stale views are written, one stdout
  line each). Each write takes 35.0 D4's write lock ([[task-35.0-gmd-0-2#d4-lock]]). The memory dir is not rendered: its files stay 0.1 and hold no
  view. The three checks then run as today, so a view the render refused is still reported as
  `stale-view`. The render step's exit counts toward the worst exit.
- **Check-only** when `--check` is given **or** `RMX_CHECK_ON` is set. The check runner sets
  `RMX_CHECK_ON` for every unit it runs, so the gate cannot write even when a caller drops the
  flag. Check-only runs no render and writes nothing. The script tells the two apart by the
  flag, with the runner's environment as the fail-safe.
- **`--view DOC`** (L536, Q278 amended) runs 35.0's `gmd view show DOC`
  ([[task-35.0-gmd-0-2#d5-view-show]]) and nothing else: no render step, no lint, parity or
  ledger step. The command prints the whole doc on stdout with each view region replaced by its
  render, writes nothing and takes no lock; the alias exits with its code (0 every view
  rendered or none; 1 a view that cannot render, its region printed as in the file and one
  stderr line naming it, or a 0.1 doc with a marker; 2 a missing file). 35.3 builds the alias
  and its test (R9); 35.0 builds the command.
- **Arguments:** the script takes `--check` and `--view DOC` off the argument list before the
  rest goes to lint (today every argument is "lint flags", passed as `"$@"`).
- **Callers that judge a tree pass `--check`:**
  - `scripts/checks/gmd-lint.sh` (the commit gate);
  - `scripts/ptest.py:731`, the release run's lint step on its checkout;
  - `tests/test_rule_docs_in_graph.py:4012`, which runs the script on a gate tree (RED adds
    the flag; GREEN does not touch tests).

  `tests/gmd_gate_tree.py` has no runner (it builds trees: `build`, `gate_files`, `gate_env`).
  The tree built at `tests/test_instruction_checks.py:893` runs the script only through
  `scripts/checks/gmd-lint.sh`, which passes the flag. `tests/test_gmd_frontmatter_refusal.py`
  (`:834`, `:955`) runs `tools/gmd/lint.py` and `check-gmd-parity.py` directly, not the
  script, so no render reaches it. `tests/suite_health_tree.py:74` writes a fake `lint-gmd.sh`
  that ignores its arguments, so it already accepts `--check`.
- `# gate-file: tools/gmd/section.py` joins the gate's file set (it imports only `lint.py`,
  which is declared), so `tests/gmd_gate_tree.py` copies it into every gate tree. {#d6-body}

## What 35.3 needs from 35.0 {#needs}

Written into 35.0 as [[task-35.0-gmd-0-2#amend-l546]] (L546), each with a RED row there and
landing upstream first (35.0 D6) in slice C:

1. `sort` takes `@anchor` and `@title` (the tie after `order`, Q309).
2. `lint.py` exposes `view_sources(path)` and `view_records(path)`, the code `stale-view`
   renders with (Q310).
3. `gmd view render PATH...`: a directory renders only the stale views under it (Q307, for D6).
4. A reading stated in SPEC §10a: a view belongs to its nearest heading, so `#plans` and its
   subsection `#standalone` each own one.
5. The write lock in 35.0 D4 (`#d4-lock`, moved there from 35.4 D7), which D6's render takes.
6. `gmd view show FILE` (`#d5-view-show`, the `gmd-view` of `#amend-gmd-view`), which D6's
   `--view` alias calls.

35.0 D2's reserved `level` stays: 35.3 stores the findings' `level` as `severity` (D1). 35.3
needs nothing from 35.4. {#needs-body}

## Files {#files}

- **New:** `scripts/records-migrate.py`; 247 records (16 + 26 + 9 + 11 + 185).
- **Changed:** `src/refmatrix/checks.py`, `src/refmatrix/brief.py`,
  `src/refmatrix/templates/checks/pop-in-commit.md`, `scripts/lint-gmd.sh`,
  `scripts/checks/gmd-lint.sh`, `scripts/ptest.py`, `scripts/bsd-tally.py`,
  `scripts/pop-drift.py`, `scripts/checks/question-cell.sh`, `.claude/checks/question-cell.md`,
  `.claude/rmx-instructions.json`; the four view docs, `workflow/ORCHESTRATION.md`,
  `.claude/skills/release-deploy/SKILL.md`, `.claude/agents/ch-bsd.local.md`,
  `.claude/skills/ch-bsd-local/SKILL.md`, `workflow/finished/pop-finished.md`.
- **Tests:** new `tests/test_bookkeeping_records.py`; `tests/test_instruction_checks.py` (`_AC7`
  cases, `_CHECK_VERSION`, `_copy_local_check` for `question-cell`);
  `tests/test_memory_brief_cli.py` (R8, G3); `tests/test_rule_docs_in_graph.py` (`--check` on
  its `lint-gmd.sh` run).
- **Not changed:** `handoff.py`, `context.py`, `open-findings`, `registry-row`,
  `fixed-is-reachable`, `workflow/bug_registry.md`, `tools/gmd/` (35.0's amendment carries the
  toolkit half), `.claude/skills/bsd-pass/SKILL.md` (D3), `tests/gmd_gate_tree.py`,
  `store.py`, `daemon.py`, `verbs.py`. {#files-body}

## RED tests {#red}

Through the entry points: the migration's CLI, `scripts/lint-gmd.sh` and the gate's
`scripts/checks/gmd-lint.sh` on a gate tree built by `tests/gmd_gate_tree.py`, the generated
`commit-msg` hook in a sandbox repo (`test_instruction_checks.py`'s harness), and `bsd-tally.py`
and `pop-drift.py` run as scripts on a scratch tree that carries `tools/gmd/`. Views are written
by `tools/gmd/gmd view render`, never by hand. The E lines are at HEAD with 35.0 (and its L546
amendment) merged. A test that reads the real tree carries `repo_guard`.

| # | test | asserts | E at HEAD |
|---|---|---|---|
| R1 | `test_bookkeeping_records.py::test_migration_writes_one_record_per_row` [the seven tables as fixtures of verbatim real rows: the 4 `\|` rows, an uppercase id, bold items, an empty cell, wikilinks and inline code in cells, a `level` column, a `[[#post-mod]]` cell, a standalone `[[task-…]] (G22)` cell, a `**0.94.0**` release cell, `Row 7's releases`, two release tables over one directory, a `CLOSED.md` row out of date order] | one record per row at D1's path, id and anchor (`agent-start-context`, `row-7-releases`); `severity` stored, `level` shown; `[[plan-of-plans#post-mod]]` in the record and the view; the `task` and `release` cells verbatim in the view; `order` seeded 10, 20, … per directory in document order, unique in each; `lint.py --strict` clean on every record and view doc; each view's rows equal its table's in order after D1's link rewrite (findings: stably by date, the moved row printed); a second run prints `already a view` for each table and changes no byte | `can't open file '…/scripts/records-migrate.py'` |
| R2 | `…::test_migration_refuses_a_lossy_table` [a duplicate id; ids equal once lowercased; a row with an extra cell; a row whose derived anchor is not anchor-safe; a section with neither its table nor its view] | exit 1 naming the table and row (or the section); the scratch tree's bytes unchanged | as R1 |
| R3 | `test_instruction_checks.py::test_check_states` [`pop-in-commit/plan-status-with-pop-record`, `merge-with-pop-record`, `pop-record-in-merge-commit-itself`, `view-reads-another-dir`, `pop-record-archived-by-git-mv`] | the hook lets the commit through: the POP's view reads `pop/queue/` (`rows/` in `view-reads-another-dir`) and the commit carries only a record there, or (the last case) moves one by `git mv` to `workflow/finished/pop/queue/` | `<case>: pop-in-commit failed on its passing state` |
| R4 | `…::test_check_states` [`question-cell/finding-record-without-question`] | a commit carrying only a findings record (its view rendered) whose BULLSHIT `question` is absent is stopped, and the stop names `findings/<id>.md`, which a reader of the rendered region cannot name | `<case>: the stop does not name question-cell` |
| R5 | `test_bookkeeping_records.py::test_bsd_tally_reads_the_records` [a stale region whose record has its question and whose region shows `-`; the reverse; a closed record] | exit 0 on the first; exit 1 naming `findings/<id>.md` on the second; the closed record counts as upheld, not open | exit 1, `… OPEN.md:<n>: BULLSHIT-level row has question '-'` |
| R6 | `…::test_pop_drift_counts_a_sha_in_a_record` [a clone head named only in a record's `refs`; one named nowhere; a record that cannot be read] | no line for the first; `POP behind <agent>` for the second; one `POP drift: cannot read <file>` line for the third | `POP behind agent-x: …` for the first |
| R7 | `…::test_real_views_serve_their_readers` (repo_guard) [the real tree; planted: `OPEN.md`'s view without `level`] | the POP's `#queue`, `#plans` and `#standalone`, `OPEN.md`, `CLOSED.md` and the two release sections each hold one view; `OPEN.md`'s `head` has `id` and `level`, the two columns `open-findings` reads; `bsd-tally.py` exits 0 on the real tree; the planted case fails | `plan-of-plans#queue holds no gmd:view` |
| R8 | `test_memory_brief_cli.py::test_contradicted_excludes_workflow_authored_citation_edges` [`pop/queue/6c#6c`, `pop/releases/0.94.0#0.94.0`, `bullshit/findings/i1g-early-b1#i1g-early-b1`, each against `adr-0087#zone-class`] | `brief.contradicted(store) == []` and the skip counts as `workflow_authored` | `assert [Brief(cls='contradicted', label='pop/queue/6c#6c vs adr-0087#zone-class', …)] == []` |
| R9 | `test_bookkeeping_records.py::test_lint_gmd_renders_by_hand_and_only_checks_at_the_gate` [a gate tree with a record edited after its view was rendered: by hand; `--check`; `RMX_CHECK_ON=commit` and no flag; `scripts/checks/gmd-lint.sh` with `RMX_CHECK_FILES` naming the record; `--view <the view doc>`; `--view` on a doc with a `view-bad-param` view] | by hand: exit 0, the view equals its render, one `rendered <file>#<anchor>` line; `--check`, `RMX_CHECK_ON` and the gate's script: exit 1 naming `stale-view`, the tree's bytes unchanged; `--view`: stdout equals `gmd view show`'s (the doc with the region rendered), no lint, parity or ledger line, exit 0, the tree's bytes unchanged; `--view` on a doc with a `view-bad-param` view: exit 1 passed through | by hand: exit 1, `[stale-view]`, the doc unchanged |
| R10 | `…::test_pop_in_commit_reads_the_sources_lint_renders` [the real POP (repo_guard); a fixture POP with a quoted `from` naming two paths, a marker inside a fence, a marker with no `from`] | every file `lint.view_sources` lists matches `checks.pop_sources`, and a file no view reads matches none | `AttributeError: module 'refmatrix.checks' has no attribute 'pop_sources'` |

{#red-table}

**Why the workflow-script tests stay** (process-v2 item 2, L386, cut process-only tests to
those that guard the live store or the generated config; 2c57b794 cut the findings-ledger
tally, the repo-scope GMD gate and other workflow-script tests on that ground). Each test below
guards a gate, or a reader that 35.3 changes. A live check proves a reader once; a test keeps
proving it after every later change. Under L555 a function is not stripped to save cost, and
these are fixture runs (the lead, 2026-12-07). {#process-tests}

- **R3, R4, R10** run the packaged and local commit checks, which are compiled into
  `.claude/rmx-instructions.json` and the `commit-msg` hook.
- **R5**: `bsd-tally.py` is a release gate (release-deploy `#checklist-release` step 3; it
  exits 1 on an unfilled or contradictory cell) and the `question-cell` check's command. 35.3
  changes what it reads, from table text to records.
- **R6**: `pop-drift.py` writes the anomaly lines of every compact handoff (a recall check) and
  the utilization watch's alerts. 35.3 changes what it reads, from the POP file to the POP plus
  its records.
- **R7** guards the readers of the real tree. `open-findings`, a packaged release check, would
  find no rows and pass silently on a view that lost its `id` or `level` column. The tally must
  hold on the real records after any later edit of the four docs or their records.
- **R9** guards the commit gate: it must never write and must still fail on a stale view. Its
  by-hand case is the behaviour the user asked for (Q307), through its entry point.
- **R1 and R2** drive the migration, a one-time rewrite of four live docs whose refusal is the
  only guard against a lossy rewrite. **R8** is product code (`brief.py`).

## Guards and mutants {#mutants}

- **Guards that pass at HEAD:**
  - G1 `pop-in-commit/plan-status-with-unread-md` stops the commit: a `.md` under `workflow/`
    that no view reads does not count.
  - G2 `open-findings/records-release-names-nothing` stops, and
    `records-release-rules-the-row` passes, with `OPEN.md` a rendered view over records.
  - G3 in `test_memory_brief_cli.py::test_contradicted_keeps_a_genuine_corpus_disagreement`: a
    `contradicts` edge from `popcorn-notes#x` is still reported.
  - The existing POP cases (a POP with no view) keep their verdicts.
- **Mutants GREEN kills:**
  1. any `workflow/` markdown counts as the POP (G1);
  2. `workflow/pop/` hardcoded instead of the view's `from` (R3, `view-reads-another-dir`);
  3. the merge commit's own record change ignored (R3);
  4. bsd-tally reads the rendered region (R5; R4: the stop names `OPEN.md:<n>`, not the
     record);
  5. bsd-tally ignores the views' `where`, so a closed record counts as open (R5);
  6. question-cell's path match misses the records (R4);
  7. pop-drift reads only the POP file (R6);
  8. `\|` stored escaped (R1);
  9. the finding title lowercased (R1; G2 then misses `i1g-early-B1`);
  10. the migration writes on a lossy table (R2);
  11. `order` seeded per table, not per directory (R1, unique in each directory);
  12. the brief namespaces matched without their `/` (G3);
  13. `lint-gmd.sh` renders under `RMX_CHECK_ON` (R9);
  14. `--check` passed through to `lint.py` (R9: lint refuses the flag, exit 2, not `stale-view`);
  15. `pop_sources` reads a fenced marker or splits a quoted `from` on its space (R10);
  16. `pop-in-commit`'s own-change diff without `--no-renames` (R3,
      `pop-record-archived-by-git-mv`);
  17. `level` stored as `level` (R1: `reserved-attr` on every finding record).
- **Live check** (GREEN, in its clone, on copies):
  - `records-migrate.py --dry-run` on the real tree prints 16, 26, 9, 4 + 7, 15 and 170 and
    its one `moved:` line;
  - `bsd-tally.py` output byte-identical before and after the migration, and `pop-drift.py`
    lines identical;
  - `pop-drift.py`'s wall time after the migration, against its 3 s recall-check bound (D4);
  - `lint-gmd.sh --check` wall time before and after, and a by-hand run's after one record
    edit;
  - the bytes a POP row-6 state edit reads and writes, before (34,132 B read) and after.
  {#mutants-body}

## Risks {#risks}

1. **A record edited, its view not rendered.** `stale-view` stops the commit in the dev tree;
   in a clone the PostToolUse leg reports it after the commit.
2. **Partial staging.** The gate lints the working tree (i1e-r1-M1), so a commit can carry a
   stale view that the tree has already re-rendered, and `open-findings` reads the staged rows.
   This is today's under-match; the recipe renders before staging.
3. **The deployed `rmx` lags the data** (0930-CF1's mechanism; Q311 accepts it). Between the
   merge and 0.94.0's deploy, the deployed `pop-in-commit` counts only the POP file. A gated
   commit that changes only an attribute no view shows is stopped (loudly) until the deploy; a
   render puts the POP in the commit whenever a shown cell changes. The deployed ingest reads 0.2
   records as 0.1 bodies until 35.0 deploys (`parse_gmd` stores the version, refuses none).
4. **247 new docs in one sync** of the dev tree's store after the merge: a normal watcher sync,
   not surgery; the merge note names it.
5. **Lint time** grows with 247 docs and seven renders; the live check measures it.
6. **A 0.2 bump can read prose as attributes** in the four docs (a `rel:` run under `{#root}`,
   a first paragraph starting `word: text`; 35.0's block-start rules decide). R1's lint on the
   fixtures and the migration's `lint-gmd.sh --check` on the real tree catch an
   `attr-block-run-on` or a stray block before the migration commit lands.
7. **A hand render can hide staleness** from a caller that judges a tree without `--check`.
   `RMX_CHECK_ON` covers the gate, and D6 names every caller that judges a tree; a new one
   passes `--check`.
8. **A hand edit inside a view region is lost.** The next hand render overwrites it with the
   records' render; its `rendered <file>#<anchor>` line is the only notice. D3 forbids such
   edits, and `OPEN.md` `#rules` (imported every session) says a row is a record.
9. **Row edits made while GREEN builds** are carried by re-running the migration on `master`
   at the merge; a branch that edited a table and merges later is redone by hand (D5).
10. **pop-drift's bound.** A load past 3 s in SessionStart shows as an anomaly in every compact
    handoff; the live check times it (D4).

Each decision was checked against these risks; none contradicts them. {#risks-body}

## Questions {#questions}

All answered by L546 (2026-12-07); the POP ids are Q303-Q311.

- **Q1 (Q303).** Which POP tables become records? **Answered (a):** queue, plans and
  standalone; the bug-groups table retires (6b's triage replaced it); dormant stays a hand table.
- **Q2 (Q304).** Closed findings? **Answered (a):** all 185, open and closed, are records;
  `OPEN.md` and `CLOSED.md` are two views split by `outcome`.
- **Q3 (Q305).** Doc ids? **Answered: namespaced, the namespace being the record's
  subdirectory** ("namespaced, but in subdirectories to keep the organization clean"): one
  subdirectory per kind, the id the path under `workflow/` (D1); `brief.py` amended (D4).
- **Q4 (Q306).** A finished POP or release row? **Answered (a):** `git mv` to
  `workflow/finished/pop/<kind>/`, id kept, one line in `pop-finished.md`; ids never reused.
- **Q5 (Q307).** Does a record edit re-render its views? **Answered: no flag;
  `scripts/lint-gmd.sh` run by hand renders stale views in place before it checks, while the
  commit-time gate stays check-only** (D6).
- **Q6 (Q308).** View columns? **Answered (a):** today's at migration, proven lossless; the
  lead trims `cols=` afterwards.
- **Q7 (Q309).** Row order? **Answered: an `order` attribute on each record** (gapped
  integers, seeded from today's order); views sort `order,@anchor`, so a reshuffle is one
  record edit; 35.0 D5's `sort` takes `@anchor` and `@title` for the tie (D1, D2).
- **Q8 (Q310).** The record API? **Answered (a):** `view_sources` and `view_records` in 35.0's
  slice C ([[task-35.0-gmd-0-2#amend-api]]).
- **Q9 (Q311).** When do the records land? **Answered (a):** in GREEN's merge, before 0.94.0
  deploys (risk 3). {#questions-list}
