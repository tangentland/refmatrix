---
gmd: "0.1"
id: task-wh-bug-site
title: "Task wh: scripts/bug-site.py prints a whole registry site (L1 literal, L2 address); the tidy refuses a new row with no proven site; a sweep lists withdraw candidates; introduced by becomes a [[commit:]] edge"
tags: [task, feature, bugs, registry, locator, 0.94.0, pop-wh]
metadata:
  node_type: task
  status: drafting
  kind: feature
  pop_row: wh
  created: 2026-12-08
  author: ch-architect (arch-wh)
---

# Task wh: where a bug was seen, written and proven by a script {#root}

> POP row wh · 0.94.0 · kind: feature, its first build: RED and GREEN apart (L415) · rulings
> L577, L578, L579, L582, L583, L584, L592 · read at `7f21020c` · **builds after 35.0 merges**
> (L592: the `[[commit:]]` target is 35.0's) · subjects: `lanes-tests` (real-input tests); no
> shared code (scripts, one new engine module, the registry), so no merge-time ch-bsd pass (L559).

rel: implements -> [[plan-of-plans#queue]] {row=wh}
rel: derives-from -> [[ledger-rulings#rulings]] {row="L577, L578, L579, L582, L583, L584, L592"}
rel: derives-from -> [[locator-forms-2026-12-07#for-bug-site]]
rel: depends-on -> [[task-35.0-gmd-0-2#d2-edges-commit]]
rel: depends-on -> [[refmatrix/adr-0009-context-pool-and-selection#amend-scope-fp]]
rel: related-to -> [[bug_registry#new]]
rel: related-to -> [[spec-lessons#subject-lanes-tests]]

## Goal {#goal}

A registry site (L578, L582, L583) is written by a script, not by hand, and the tidy proves it
before it folds a row. Four pieces: (1) `scripts/bug-site.py <path>:<line>` prints the whole
site, its L1 literal and, for Python, its L2 structural address (meas-loc's two kept layers);
(2) `scripts/bug-registry-tidy.py` refuses a new row with no site and proves each site's literal
and each `pattern:` at its sha; (3) `bug-registry-tidy.py --sweep` lists open rows whose
literal matches nothing at HEAD as L577 withdraw candidates; (4) a row's `introduced by <sha>`
is rendered as a `rel: introduced-by -> [[commit:<sha>]]` edge through 35.0's commit target.
Site edges (`[[code:]]`) are 36.9's, not this task's (L592). L1 and L2 are written as one
engine module so that 36.9 moves it, never copies it (ADR 0009 `#amend-scope-fp`, the last
bullet). {#goal-body}

## D1. The engine module {#d1-module}

`src/refmatrix/code_sites.py` (new; engine layer: imports neither `cli` nor `verbs`, opens no
store, stdlib plus `git` subprocesses; beside 36.1's `code_areas`). It is the one home of the
site form, its parser and the re-find; `scripts/bug-site.py` and the tidy are thin callers.
36.9 moves this file into the `pool` family with `git mv` and its callers' one import line
change; nothing is copied ([[#q1]]). Public surface (names GREEN may refine, one function per
job): {#d1-lead}

- `site(repo, path, line, *, sha="HEAD") -> Site`: the sha (8 hex, `git rev-parse
  --short=8`, which lengthens a prefix that is ambiguous), path, line, qualname, literal (or
  ambiguous with its count), offset, address (Python only).
- `format_site(Site) -> str`: the cell form of [[#d2-form]].
- `parse_cell(text) -> Cell`: the sites, the patterns and a `no site:` reason found in a
  `File(s)` cell, and the spans it could not parse.
- `prove(repo, Site) -> list[str]` and `prove_pattern(repo, Pattern, site) -> list[str]`:
  the failures, empty when proven ([[#d4-tidy]]).
- `refind(repo, Site, *, at="HEAD") -> Refind`: [[#d5-sweep]]'s states.

Every git call goes through one helper with a timeout (30 s per call); a timeout or a non-zero
exit raises an error naming the command, never an empty answer. A file is read at the sha
(`git cat-file --batch`, one process per run), never from the working tree.

## D2. The site, as written {#d2-form}

```text
`<sha>:<path>:<line>` (`<qualname>`) "<literal>"[ @<k>]
`<sha>:<path>:<line>` (`<qualname>`) locator: ambiguous (<n>)
pattern: /<regex>/ (<n> at <sha>)
no site: <reason>
```

{#d2-block}

- **qualname** (L582). Python: the innermost `def`, `async def` or `class` whose span (first
  decorator to `end_lineno`) holds the line, dotted (`Class.method`, `outer.inner`, `Class` for
  a class body), else `<module>`; a def's header line belongs to that def (meas-loc's
  `innermost`). A GMD `.md` file (frontmatter `gmd:`): `<doc id>#<anchor>` of the nearest
  anchored heading above the line, else `<doc id>`. Any other file: `<module>` ([[#q9]]).
- **literal** (L583, grown around the site: [[locator-forms-2026-12-07#for-bug-site-notes]]).
  Lines are compared stripped. The scope is the qualname's span (Python, one scope holding the
  line), else the file. For n = 1, 2, 3, the windows of n consecutive lines that hold the site
  are tried in a fixed order, the site at the window's top first: n = 2 tries `[L, L+1]`, then
  `[L-1, L]`; n = 3 tries `[L, L+2]`, `[L-1, L+1]`, `[L-2, L]`. The first window whose stripped
  run occurs exactly once in the scope is the literal: its lines stripped and joined by ` ⏎ `.
  The down-first order keeps every hand-written single-line and down-grown site valid.
- **`@<k>`**: the site's position in the run, 1-based, written only when k > 1 (an up-grown
  window). Without it a re-find returns the run's first line, not the site ([[#q2]]).
- **Escapes in the literal** (real input: two of the seven hand-written sites at `7f21020c` cut
  their text at an inner `"`, `"link_plan.append(("`): inside the quotes `"` is written `\"`
  and `|` is written `\|` (a table cell); every other backslash is literal. The parser reads
  left to right, so the closing quote is the first `"` not escaped ([[#q3]]).
- **ambiguous**: no window of 1 to 3 lines is unique in the scope; `<n>` is the occurrence count
  of the site-first 3-line run. Such a site has no L1; its re-find is L2 only.
- **A blank line is refused** (exit 1): it has no literal.
- **pattern** (L579): the census of siblings. Dialect `git grep -E` (POSIX ERE, what a writer
  runs by hand); `<n>` is the count of matching lines over the tree at `<sha>`
  (`git grep -c -E -e <re> <sha>`, summed). In the cell `|` is written `\|`, unescaped by the
  tidy's existing cell split. Optional.
- **`no site: <reason>`**: the explicit form for a bug with no file line (a process or agent
  behaviour; 101 of 642 rows, 0.157, have no code site, meas-loc `#answer`). Counted and printed
  by the tidy, never silent ([[#q4]]).
- **Several sites** in one cell are separate `` `<sha>:<path>:<line>` `` spans; prose around them
  is ignored by the parser and kept in the cell.

## D3. `scripts/bug-site.py` {#d3-script}

```text
bug-site.py [--sha <rev>] [--pattern <ERE>] <path>:<line> | <sha>:<path>:<line> ...
```

- **stdout, per site:** line 1 is the cell form ([[#d2-form]]), ready to paste; then
  `addr: <address>` (Python only: the qualname, `/`, then the typed `ast` steps from the def or
  the module to the innermost statement holding the line, `field[i]:Type` joined by `/`, a
  scalar field as `field:Type`, plus `+<j>` when the line is the statement's `j`-th line after
  its first: meas-loc measured first lines only, [[#risks]]); then `introduced (candidate):
  <sha8> <subject>` from `git log -S'<site line, stripped>' --reverse --format='%h %s' -- <path>`
  at the sha, first line, or `introduced (candidate): none found`. With `--pattern`, a last line
  `pattern: /<re>/ (<n> at <sha8>)`; a pattern that does not match the site line is exit 1.
- **The sha** defaults to `HEAD` of the tree the writer stands in. When the working file differs
  from the sha's at that line, the script exits 1 naming both texts and the fix (commit, or
  `--sha`): the writer's line number may be the working copy's.
- **A `<sha>:<path>:<line>` argument** recomputes a written site (the writer checks a cell).
- **Exit:** 0 printed; 1 refused (blank line, line past EOF, path absent at the sha, pattern not
  matching the site, working-copy mismatch); 2 could not run (not a repo, git error or timeout),
  stderr naming the command. Run as the tidy is: `PYTHONPATH=src .venv-eval/bin/python
  scripts/bug-site.py …` (or `python3` with `src` on the path; stdlib only).

## D4. The tidy refuses an unproven new row {#d4-tidy}

`scripts/bug-registry-tidy.py` (and `--dry-run`) judges every row of `#new` before it writes
anything. Rows already folded are not re-judged (they predate the guard; the sweep reports
them). One failure refuses the whole run, exit 1, each failing row and reason on its own line,
and the fix (`run scripts/bug-site.py <path>:<line> and paste its first line`); nothing is
written. {#d4-lead}

- **A new row needs a site:** its `File(s)` cell parses to at least one site, or to
  `no site: <reason>` with a non-empty reason. Path-only cells (`` `a.py` ``) are refused.
- **Each site is proven at its sha** (`prove`): the sha is a commit; the path exists there; the
  line is within the file; for Python and GMD files the qualname equals the computed one; the
  literal, unescaped and split on ` ⏎ `, equals the stripped lines at `line - k + 1` onward and
  occurs exactly once in the scope (validity, not minimality: a run one line longer than needed
  passes); an `ambiguous (<n>)` site has no unique window and the same `<n>`.
- **Each pattern is proven** (`prove_pattern`): it compiles under `git grep -E`; it matches the
  line of the site it follows (the cell's preceding site) at that site's sha; the recorded `<n>`
  equals the count at its own sha. The count is printed either way, so the guard can fail and
  says by how much.
- **`introduced by <sha>`** in the Root cause cell: each sha is a commit (`git cat-file -e
  <sha>^{commit}`); a new row says `introduced by <sha>` or `introduced: unknown` (L578,
  [[#q5]]).
- **The summary line** gains `new rows: <n> (sites <s>, no site <z>, patterns <p>, introduced by
  <i>, unknown <u>)`.

## D5. The sweep {#d5-sweep}

`bug-registry-tidy.py --sweep`: read-only (writes nothing, implies no fold), over the open rows
(Details sections and `#new`) through the tidy's own `load()` (one registry reader, [[#q7]]).
For each site, `refind` at HEAD: {#d5-lead}

1. **L1** (meas-loc L5b's literal steps): the run unique in the qualname's body at HEAD (same
   path, else the one file defining the qualname: candidates by `git grep -E` for the leaf's
   `def`/`class` line, confirmed by parsing), else unique in the same path, else unique in the
   tracked tree (`git grep -F` on the run's first line, then the run checked). A hit is
   `found <path>:<line>` (the site line: the run's start plus `k - 1`).
2. **L2** (Python only, after an L1 miss or an ambiguous literal): the address computed at the
   site's sha, resolved at HEAD by meas-loc's `resolve_struct` rule (same path, else the one
   file with the qualname; every step's field, index and type must match; several scopes with
   the qualname must give one line). A hit is `changed, candidate <path>:<line>`, never a
   located site (meas-loc: the resolver answers for lines that are gone).
3. Neither: `gone?`.

{#d5-steps}

- **A withdraw candidate** (L577) is an open row whose every site with a literal is an L1 miss.
  Its L2 answers are printed beside it. A row with some sites missed is listed as `partly
  gone`. A site with an ambiguous literal is never a candidate by itself.
- **Patterns** are re-counted at HEAD: `pattern <re>: <n> at <sha> -> <m> at HEAD`.
- **Counted, never skipped silently:** `rows: <open>; with sites <w>; no wh site <p> (path-only,
  not judged); no site <z>`; `sites: found <f>, changed <c>, gone? <g>, ambiguous <a>,
  unprovable at their own sha <u>` (a site whose literal fails `prove` at its sha is named: the
  two cut hand-written sites at `7f21020c` are such).
- The sweep reports and never acts: a withdraw is the lead's registry edit (L577).

## D6. `introduced by` as a `[[commit:]]` edge {#d6-commit}

- **Version.** `workflow/bug_registry.md` and `workflow/finished/bugs.md` move to `gmd: "0.2"`
  (35.0 reads `[[commit:]]` only in 0.2 docs, [[task-35.0-gmd-0-2#d2-edges-commit]]); the
  tidy's default frontmatter for a new archive says `"0.2"`. The tidy refuses to render an edge
  into a registry whose frontmatter is not `"0.2"`, naming the file (exit 2), so it never writes
  a `dangling-doc`.
- **Render.** `section(e)` writes, after the `### bug-NNN {#bug-NNN}` heading and a blank line,
  one `rel: introduced-by -> [[commit:<sha>]]` per distinct sha its Root cause names
  (`introduced by` followed by an optional backtick and 7 to 40 hex), then a blank line, then
  the field list. A 7-hex sha is written as its 8-hex prefix (`git rev-parse --short=8`), since
  35.0's lint refuses fewer than 8. Every run renders every entry this way, so the folded rows
  that already say `introduced by` (7 at `7f21020c`) gain their edge at the first run, and the
  render stays idempotent. `parse_sections` skips the `rel:` lines, so a re-run reads the same
  entry. No attributes: the site edges, which carry them, are 36.9's ([[#q6]]).
- **Verb.** `introduced-by` joins `.gmd/config.yml` `extra_verbs` (the strict gate fails an
  undeclared verb).
- **The graph.** Nothing else in this task: 35.0's bridge creates `commit/<full sha>` and links
  the edge when it ingests the registry (`workflow/` is a corpus root); 35.0's lint resolves the
  sha in git (`dangling-commit` for a sha the repo lacks).

## D7. The rule text {#d7-rule}

GREEN updates, in the same commit as the code: `.claude/rules/bug-registry.md` (the site
paragraph: "`scripts/bug-site.py <path>:<line>` prints the whole site: paste its first line",
the `@<k>` and escape rules, `no site:`, the tidy's refusal, `--sweep` beside L577's drop pass),
`workflow/bug_registry.md` `#new-body`, and `.claude/agents/ch-bsd.local.md` (its Sites
paragraph points at the script). The rule loads in every session: the edit replaces text, it
adds at most 300 B net (measured with `wc -c` before and after, in the summary).

## Acceptance criteria {#acceptance}

Each names its test ([[#red]]). The script cases run the scripts as a user runs them
(subprocess, `PYTHONPATH` to this checkout's `src`) in a throwaway git repo under a short
`mkdtemp()` root holding real commits; the store case runs `rmx ingest-gmd` on a
`rmx_sandbox.short_root` store. No live store, no live registry write. {#acceptance-lead}

- **AC-1 A site is printed whole.** For a method line, a module-level line, a nested function, a
  decorated def's decorator line, a continuation line and a GMD doc line: the cell form, the
  qualname, the address (Python) and the candidate. R1.
- **AC-2 The literal grows around the site.** One line when unique; down when the next line makes
  it unique; up with `@2` when only the previous line does; three lines; `ambiguous (<n>)` past
  three; a line holding `"` and `|` printed escaped and re-read whole. R2.
- **AC-3 The script refuses** a blank line, a line past EOF, a missing path, a working-copy
  mismatch and a pattern that misses the site (exit 1), and a non-repo (exit 2), each named. R3.
- **AC-4 The tidy refuses an unproven new row** (path-only cell; wrong literal; literal not
  unique; wrong qualname; sha not a commit; pattern count off; pattern missing the line;
  `introduced by` a non-commit; no introduced clause) and writes nothing; a proven row and a
  `no site:` row fold. R4.
- **AC-5 The sweep** reports found, changed-candidate and gone sites, the withdraw candidates and
  the pattern re-count, and writes nothing. R5.
- **AC-6 The sweep on this checkout** exits 0 and counts every open row once. R6.
- **AC-7 The edge is rendered** under the bug's heading, idempotently, 8-hex, refused into a 0.1
  registry; the result lints clean at 0.2 and a planted bad sha is `dangling-commit`. R7.
- **AC-8 The edge reaches the graph:** after `rmx ingest-gmd` of the tidied registry, the link
  `introduced-by` from `bug_registry#bug-<n>` to `commit/<full sha>` exists. R8.
- **AC-9 The real registry tidies:** `--dry-run` on this checkout exits 0 at GREEN's base (no new
  row there is unproven, or the lead fixes it first). R9.

## RED tests {#red}

RED writes these; each fails at its base (master after 35.0's merge) for the reason in the last
column. `tests/test_bug_site.py` is the feature's one new file (`#test-discipline` rule 2); the
tidy cases extend `tests/test_bug_registry_tidy.py`, whose existing fixture row `bug-903` RED
changes to carry `no site: fixture` (it would be refused now; the test's subject, withdrawn
rows, is unchanged). Real inputs ([[spec-lessons#t-real-input]]): R2's quote case is the real
line `link_plan.append(("calls", to_func, (from_file, from_func)))` of `ingest.py` at `6eed8fd6`,
copied into the fixture repo; R6 and R9 read this checkout. {#red-lead}

| # | test (file) | entry point | asserts | E at base |
|---|---|---|---|---|
| R1 | `test_a_site_is_printed_whole` [method, module line, nested def, decorator line, continuation line, GMD doc line] (`tests/test_bug_site.py`) | `bug-site.py <path>:<line>` | line 1 equals the expected cell form; `addr:` (Python) and `introduced (candidate): <sha8>` lines | `No such file` (script) |
| R2 | `test_the_literal_grows_around_the_site` [unique line; down; up `@2`; three lines; ambiguous with its count; the real quoted line] (same) | `bug-site.py` | the literal and offset; the quoted line printed with `\"` and round-trips through `bug-site.py <sha>:<path>:<line>` | `No such file` |
| R3 | `test_bug_site_refuses_what_it_cannot_locate` [blank; past EOF; missing path; dirty line; pattern missing the site; outside a repo] (same) | `bug-site.py` | exit 1 (exit 2 outside a repo), stderr names the case; nothing on stdout | `No such file` |
| R4 | `test_the_tidy_refuses_an_unproven_new_row` [path-only; literal changed by one char; literal not unique; wrong qualname; unknown sha; pattern count off by one; pattern missing the line; `introduced by` a blob sha; no introduced clause; then a proven row, a `no site:` row] (`tests/test_bug_registry_tidy.py`) | `bug-registry-tidy.py` | each bad case: exit 1, the row id and reason on stderr, both registry files byte-identical; the good rows fold, summary counts them | exit 0 (the row folds) |
| R5 | `test_the_sweep_lists_withdraw_candidates` [a site whose line survives moved; one rewritten (L2 hit); one deleted; a row with one of two sites gone; a pattern whose count changed] (same file) | `bug-registry-tidy.py --sweep` | `found`, `changed, candidate`, `gone?`; the candidate and `partly gone` lists; the pattern line; files unchanged | `unrecognized arguments: --sweep` |
| R6 | `test_the_sweep_runs_on_the_real_registry` (same file, read-only on this checkout) | `--sweep` | exit 0; the row counts sum to the open rows `checks.registry_rows` reads; every wh-form site of the registry is in one state | `unrecognized arguments: --sweep` |
| R7 | `test_introduced_by_is_rendered_as_a_commit_edge` [a 7-hex and an 8-hex `introduced by`; two shas; a re-run; a `"0.1"` registry; a planted unknown sha] (same file) | `bug-registry-tidy.py`, then `tools/gmd/lint.py --strict` | one `rel: introduced-by -> [[commit:<8+ hex>]]` per sha under the heading; a second run byte-identical; the 0.1 registry exit 2 named; lint 0 errors, and `dangling-commit` for the planted sha | no `rel:` line rendered |
| R8 | `test_introduced_by_reaches_the_commit_node` (extends the file holding 35.0's A12, `test_commit_targets_resolve_in_git`) | tidy, then `rmx ingest-gmd` on a short-root store | the `introduced-by` link from `bug_registry#bug-<n>` to `commit/<full sha>`; the written prefix is its alias | no such link |
| R9 | `test_the_real_registry_tidies` (`tests/test_bug_registry_tidy.py`, read-only) | `bug-registry-tidy.py --dry-run` on this checkout | exit 0; `dry run: nothing written` | the new summary line is absent |

{#red-table}

## Files {#files}

- `src/refmatrix/code_sites.py` (new, [[#d1-module]]).
- `scripts/bug-site.py` (new, thin, [[#d3-script]]).
- `scripts/bug-registry-tidy.py`: [[#d4-tidy]], [[#d5-sweep]], [[#d6-commit]].
- `workflow/bug_registry.md`, `workflow/finished/bugs.md`: `gmd: "0.2"`, the rendered edges
  (written by a tidy run, the lead's, at the merge), `#new-body`.
- `.gmd/config.yml`: `introduced-by` in `extra_verbs`.
- `.claude/rules/bug-registry.md`, `.claude/agents/ch-bsd.local.md` ([[#d7-rule]]).
- Tests: `tests/test_bug_site.py` (new), `tests/test_bug_registry_tidy.py`, the file holding
  35.0's A12.

{#files-body}

## Risks (self-audit) {#risks}

- **SA-1 real:** GREEN's summary pastes `bug-site.py` on three real lines of this checkout
  (a method, a module line, a `.md` line), the tidy `--dry-run` and `--sweep` on this checkout,
  and lint of the registry at 0.2.
- **SA-2 wiring:** every case runs the script or the tidy as a subprocess; R8 goes through the
  bridge on a throwaway store.
- **SA-3 census:** the registry's readers are `checks.registry_rows` (id, status, fix; the 0.2
  bump and the `rel:` lines do not touch the tables it reads), the tidy's `load()` and 35.0's
  B7 (a copy of the registry round-trips per section; the new `rel:` lines are inside sections).
  The site form's writers are the rule, `#new-body` and ch-bsd's overlay (D7). No other script
  parses `File(s)`: `rmx grep "File(s)"` at GREEN's base confirms it, in the summary.
- **SA-4 bound:** one `git cat-file --batch` per run for file reads; `git grep -c` once per
  pattern; `git log -S` once per printed site; every call 30 s, loud on timeout. The sweep over
  the open rows reads only the rows with sites (7 today).
- **SA-6 the guard can fire:** R4 plants each failure in a real commit; R7 plants a bad sha for
  lint.
- **SA-7 loud:** refusals name the row and reason; the sweep counts path-only and unprovable
  sites; a timeout names its command.
- **SA-8 handoff:** site edges (`[[code:]]`), `at` and `fp`, and the move into `pool` are 36.9's
  ([[task-36.9-typed-scopes#d4-recorder]]); reading a wh site as a `code:` scope is 36.2's
  backfill (ADR 0009 `#amend-scope-backfill`). The two cut hand-written sites are fixed by the
  lead from the sweep's list, not by this task.
- **SA-9 the number:** a pattern's recorded count is compared with git's count at the same sha,
  and the sweep's row counts with `checks.registry_rows`.
- **SA-10 power:** R4 pairs every refused case with the proven row in the same fixture repo; R7's
  lint leg fails when the line is absent and when the sha is bad.
- **Unmeasured:** the around-the-site windows and L2 on a continuation line (`+<j>`) were not in
  meas-loc's sample (statement first lines only, down-grown runs); the sweep's `changed,
  candidate` is labelled a candidate for that reason too.
- **The 0.2 bump** turns on 0.2 lint for the registry (attribute blocks, `duplicate-edge`).
  GREEN runs the strict gate over both files at the bump and fixes any finding in the same
  commit; a detail section's first line is a list item, never an attribute line.
- **Spec lessons:** `g-level` (this is POP row wh's feature, one spec); `t-real-input` (R2, R6,
  R9); `m-contradicting-specs`: the existing withdrawn-row test's fixture changes (named above),
  and 35.0's B7 reads the registry; `i-stale-by-another-task`: 35.0 (red-350, in flight) owns
  lint and the bridge, so GREEN starts from master after 35.0's merge and re-reads
  `#d2-edges-commit` there.

## Questions {#questions}

For the lead (L562); each with options and my pick. The spec is written on the picks.
**Answered by the lead (A1, 2026-12-08): Q1 to Q9 all (a).** The two hand-written sites cut at
an inner `"` are the lead's to rewrite with `bug-site.py` once it lands. {#questions-lead}

1. **Q1 Where L1 and L2 live** {#q1}: (a) `src/refmatrix/code_sites.py` now, moved by 36.9 into
   `pool` with `git mv`; (b) inside `scripts/bug-site.py`, moved by 36.9 into `src` (the tidy
   cannot import a dashed script, so it would need a copy or a loader); (c) `pool_sites.py` now,
   a family member before its core exists. **Pick (a).**
2. **Q2 The site line in an up-grown run** {#q2}: (a) an `@<k>` suffix, omitted for k = 1;
   (b) down-only runs (meas-loc's measured form; the note's "around" not built); (c) a marker
   inside the literal. **Pick (a):** the brief asks for around-the-site runs, and (c) breaks
   `git grep -F` on the text.
3. **Q3 Quotes and pipes in the literal** {#q3}: (a) `\"` and `\|`, every other backslash literal;
   (b) backticks instead of quotes (a code span cannot hold a backtick); (c) the closing quote is
   the last `"` of the site's span (breaks when prose or a pattern with `"` follows). **Pick (a).**
4. **Q4 A bug with no file line** {#q4}: (a) `no site: <reason>`, counted; (b) every row must
   name a file line (a doc line for process bugs). **Pick (a):** 0.157 of rows have no code site.
5. **Q5 The introduced clause** {#q5}: (a) required on a new row (`introduced by <sha>` or
   `introduced: unknown`); (b) optional, checked only when present. **Pick (a):** L578 states it
   as part of every new row, and the M7/M8 author join reads it.
6. **Q6 The edge's verb and attributes** {#q6}: (a) `introduced-by`, no attributes; (b) a
   standard verb (`derives-from`), which misreads the relation. **Pick (a).**
7. **Q7 Where the sweep lives** {#q7}: (a) `bug-registry-tidy.py --sweep`, on the tidy's one
   reader; (b) `bug-site.py --sweep`, a second registry reader. **Pick (a).**
8. **Q8 The pattern dialect** {#q8}: (a) `git grep -E` over the tree at the sha; (b) Python `re`
   over the files at the sha (closer to `\d`, slower, not what a writer runs). **Pick (a).**
9. **Q9 The qualname of a non-Python line** {#q9}: (a) a GMD doc's `<id>#<anchor>`, else
   `<module>`; (b) `<module>` for every non-Python file. **Pick (a):** docs-process bugs sit in
   GMD docs, and the anchor is a graph node 36.2 can link.
