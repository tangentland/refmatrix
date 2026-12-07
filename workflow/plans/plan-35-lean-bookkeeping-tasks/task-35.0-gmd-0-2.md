---
gmd: "0.1"
id: task-35.0-gmd-0-2
title: "Task 35.0: GMD 0.2: node attributes, section extent and the write contract, generated views, GMD's canonical home"
tags: [task, feature, gmd, plan-35, bookkeeping]
metadata:
  node_type: task
  status: approved
  kind: feature
  plan: plan-35-lean-bookkeeping
  created: 2026-12-07
  updated: 2026-12-07
---

# Task 35.0: GMD 0.2 {#root}

> Plan-35 task 35.0 · kind: feature (RED and GREEN apart) · rulings L523, L524, L534 · 0.94.0,
> built first · read at `267acc78` · status drafting (the lead approves).

rel: implements -> [[plan-35-lean-bookkeeping#tasks]]
rel: derives-from -> [[ledger-rulings#rulings]]
rel: derives-from -> [[agent-brief-arch-350]]
rel: derives-from -> [[impression_bsd_doc_edit_is_graph_mutation]]
rel: depends-on -> [[refmatrix/gmd-spec#block-ids]]
rel: depends-on -> [[refmatrix/gmd-spec#typed-edges]]
rel: depends-on -> [[refmatrix/gmd-spec#declare]]
rel: related-to -> [[task-1s-gmd-section-verb#replace]]

**Why.** A bookkeeping edit today reads and rewrites a whole table: POP row 6c was one ~3,500
character cell, edited by exact string replacement. GMD 0.2 makes a record a section with
`key: value` lines, lets a tool read or replace one section or one field, and makes an index table
a view that lint proves equal to its records. Every edit then reads and writes one record. {#why}

## What the reading found {#found}

1. **The canonical home.** `~/claude_tools/gmd` is a git repo (`main` at `a541248`, clean).
   `tools/gmd/lint.py`, `slice.py` and `migrate_memory.py` are byte-identical to it. `docs/gmd/
   SPEC.md` differs only in its `id` (`refmatrix/gmd-spec` against `gmd-spec`). `init.py`,
   `lint-memory.sh`, `gmd` and `PRIMER.md` are localized on purpose (paths, one sentence). The
   real drift is `tools/gmd/audit.py`: it misses upstream's bug-179 fix (register only the
   first id on a line, none on `rel:`). Nothing checks the mirror. Two runtime paths run the
   upstream lint (the memory PostToolUse hook, and save-state at `handoff.py:886`). The repo gate
   runs the mirrored copy. {#found-home}
2. **Attributes exist in part.** SPEC §3 already allows `{#s1 kind=store}`. `parse_gmd` stores
   these in entity meta with `**node.attrs` written last (`ingest_gmd.py:1933`), so an attribute
   named `line` or `level` would overwrite the store's own key. The only uses are SPEC's examples
   and one `alias=`. {#found-attrs}
3. **Section read and replace is already specced.** [[task-1s-gmd-section-verb]] (L466,
   approved by L468) is POP row 1s: an rmx verb that reads and replaces a section by
   `doc#anchor`, with an extent rule (D2) and a graph-diff write contract (D4). Plan-35's 35.4 is
   the same item, and the POP does not link the two. 1s's Q-g kept the extent out of SPEC.
   L524, which is later, puts it in. {#found-1s}
4. **The "five POP readers".** Only `checks.py` parses rows: `builtin_open_findings` reads
   OPEN.md's table by its `level` header (`_table_rows`), and the registry checks read registry
   rows. `builtin_pop_in_commit` tests only that the POP file is in the commit and reads a plan's
   status. `scripts/pop-drift.py` searches the POP text for sha prefixes. `brief.py` excludes
   `plan-of-plans` node ids by regex (`_WORKFLOW_NODE_RE`). `context.py` and `handoff.py` read no
   POP content. {#found-readers}
5. **Versions.** All 1,911 docs and memory files in scope, and the 17 upstream docs, declare
   `gmd: "0.1"`. No other value is in use. {#found-versions}

## D1. Versioning {#d1-version}

- `gmd: "0.2"` declares 0.2. A `"0.1"` doc keeps its exact 0.1 meaning: under the 0.2 toolkit,
  lint reports the same issues for it, and `parse_gmd` returns the same nodes, edges, refs and
  attributes (guard G1). Attribute blocks (D2) and view markers (D5) are read only in 0.2 docs.
  The inline attribute list (`{#id k=v}`, SPEC §3) is 0.1 syntax, so a 0.1 doc keeps it.
- **The one exception: a view marker in a 0.1 doc** is an error, `needs-0.2`. Otherwise it is a
  comment that nothing checks. No 0.1 doc in scope carries one today.
- The section tooling (D3, D4) adds no syntax and works on both versions.
- Any other `gmd:` value is a warning, `unknown-gmd-version`. Such a doc is read as 0.1, so a
  mistyped 0.2 doc would silently lose its attributes. Refmatrix's `--strict` gate fails on the
  warning; other projects see it as a warning only.
- Memory files stay 0.1 (MEMORY-RULES). `gmd version` prints `gmd 0.2 (spec v0.2)`. {#d1-body}

## D2. Node attributes {#d2-attributes}

```markdown
## Row 6c: the fix round {#6c}

state: GREEN running (green-6d `95e9c42b`)
next: the lead's merge read
release: 0.94.0
refs: [[task-6d#red]], L531
rel: depends-on -> [[#6b]]

Prose, if any, after a blank line.
```

- **Attribute line:** `^([a-z][a-z0-9_-]*): (.*\S)$` at column 0, with any key except `rel`.
- **Attribute block.** In a 0.2 doc, the block starts at the first non-blank line after an
  anchored heading. It runs while each line is an attribute line or a `rel:` line, and it must
  hold at least one attribute line. A blank line, a heading, a fence or EOF ends it. If a
  non-blank line of any other shape comes before that end, lint reports `attr-block-run-on`, so
  a mistyped key (`Next:`) never turns silently into prose. A `rel:` line inside the block stays
  an edge of the heading, as it is today.
- **Owner.** The block belongs to the anchored heading it follows. That is also where the store
  attaches `rel:` lines (bug-036). Paragraph and list-item nodes keep the inline form,
  `{#id k=v}` (SPEC §3). A block under a heading with no anchor is an error, `attr-no-anchor`:
  an attribute must be addressable, and an auto `_hN` id is not stable.
- **Values** are strings: the rest of the line, trimmed, with no YAML typing and never more than
  one line. A `[[…]]` in a value is a reference: a `mentions` edge, which lint resolves like any
  body link. Inline code masks as usual.
- **Errors (0.2 docs only):**
  - `duplicate-attr`: a key twice in one block.
  - `attr-conflict`: a key that is both in the block and in the heading's inline list.
  - `reserved-attr`: one of `id`, `rel`, `alias`, `aliases`, `doc`, `anchor`, `level`, `line`,
    `gmd_node`, whether inline or in a block.
  - `anchor-on-attr`: a `{#…}` on an attribute line. Like a `rel:` line, an attribute line is
    not a block, and neither parser registers an anchor there.
- **The parsers.** A node's attributes are its inline ones plus its block ones.
  - Lint keeps them per anchor (`Doc.attrs`).
  - `parse_gmd` fills `GmdNode.attrs` from both forms. Attribute lines stay in `body_lines`, so
    the node's tldr shows them, and their links are harvested as today.
  - Entity meta takes the attributes, then writes the structural keys after them. An attribute
    can no longer overwrite `doc`, `anchor`, `level`, `line`, `gmd_node` or `aliases`.
- **Order.** A node's attributes are its inline pairs in their written order, then its block
  pairs in theirs. `gmd attr get` prints them in that order.
- **Parity.** `scripts/check-gmd-parity.py` compares lint's and `parse_gmd`'s attribute maps for
  each anchor. Its anchor comparison covers `anchor-on-attr` lines on both sides.
  - A disagreement is one error line, `[attr-parity] <file>#<anchor>: lint {…} ingester {…}`.
  - The summary line adds `attributes: <n> sets compared`. A gate that compared none must say
    so, not read as clean. {#d2-body}

## D3. Section extent {#d3-extent}

The extent rules are 1s D2's, adopted into SPEC as the single definition:

- **Heading section.** It runs from the heading line to the last non-blank line before the next
  heading at the same or a higher level (anchored or not, outside fences), or to EOF.
  Subsections are included.
- **Table row:** its own line.
- **List item.** It starts at its marker line. It runs up to, but not including, the first line
  that is either:
  - a non-blank line no deeper than the marker that starts a list item, a heading, a fence, a
    table row or a `rel:` line; or
  - a non-blank line no deeper than the marker that follows a blank line.

  Trailing blank lines are not part of it. This takes in lazy continuation lines, nested items
  and indented loose content.
- **Paragraph or blockquote:** bounded by blank lines, a heading or a fence.
- **Not addressable:** an anchor inside a fence, `__root__`, an auto `_hN` id, a fence info
  string. Fenced lines never end an extent.
- **Hash.** The extent's bytes run from the start of its first line through the newline that
  ends its last line. Its `sha` is the sha256 of those bytes. {#d3-body}

**Refusals when addressing.** The toolkit addresses by `FILE#ANCHOR` and refuses with a named
reason. Resolving a doc id to a file is the 35.4 verb's job, not the toolkit's. {#d3-refusals}

- **Exit 2, an invocation error:** a missing or unreadable file, a ref with no `#`, a bad flag.
- **Exit 1, refused:**
  - a file that is not UTF-8, or that holds a CR;
  - a doc that lint does not treat as GMD (lint's own rule, memory files included);
  - an empty anchor, which names the doc's top-level anchors;
  - an unknown anchor, which names up to 5 close ids (difflib);
  - an anchor that is not addressable (the list above);
  - an anchor carried twice, which names both lines.

  35.4 passes these anchor-level reasons on verbatim ([[task-35.4-section-verb#carry]]).
  {#d3-refusals-list}

## D4. Reading and replacing: the write contract {#d4-write}

SPEC 0.2 states the contract normatively (§6b). It is implemented once, in the new
`tools/gmd/section.py`. 1s D4 is the source; it is written out here because this is now the one
place it lives. [[task-35.4-section-verb#d7-concurrency]] adds the write lock. {#d4-lead}

**The interpreter.** `section.py` is stdlib only. It runs on Python 3.9, as `lint.py` does: it
uses `from __future__ import annotations`, no `match`, and no API newer than 3.9. The `gmd`
dispatcher runs `python3` from `PATH`, and on this machine that is `/usr/bin/python3`, 3.9.6
([[task-35.4-section-verb#found-toolkit]]). {#d4-python}

**Read (`section get`).** {#d4-read}

- **`--max-bytes N`** defaults to 16,000. 0 means the whole section, and a negative value is
  exit 2. `text` is the longest whole-line prefix that fits; `bytes` and `sha` are always the
  whole section's.
- **stdout** is `text` exactly, so `> file` round-trips. stderr gets one line, `gmd section:
  <path>:<a>-<b> #<anchor> <bytes> B sha <12 hex>`. When the text is cut, stderr also gets
  `truncated at <n> of <bytes> B; --max-bytes 0 reads it whole; children: #a (n B), …`.
- **`--json`** prints `{anchor, kind: heading|block, level, lines: [first, last], bytes, sha,
  text, truncated, children: [{anchor, title, line, bytes}]}`. The 35.4 verb adds `ref`,
  `doc_id`, `repo`, `path` and `toolkit`.

**Replace (`section set`).** Steps 1-5 run on a dry run and on an apply alike. {#d4-replace}

1. **Locate and normalise.** Locate the section (D3) in the file's bytes, B0. Drop trailing
   blank lines from the content and end it with one newline. If the content equals the current
   section, the result is `{changed: false}`: nothing is written and `base` is not checked.
   This check comes before the base check, and a replay depends on that order.
2. **Shape.** For a heading section, the content's first line is a heading at the same level
   that carries the target anchor. For a block, the content carries the anchor. The target
   anchor is never renamed or dropped.
3. **Splice.** B1 is the bytes before the span, then the content, then the bytes after the span.
   Nothing outside the span changes.
4. **Gates on B1.** Each gate refuses and names what it saw.
   - Fence lines are balanced (SPEC §2 `#fences`).
   - No id appears twice, and no line carries two `{#…}` outside inline code.
   - The target, located again in B1, spans exactly the content. That stops a sibling heading,
     a level change or a split block.
   - **The graph diff** parses B0 and B1 whole, with lint's `parse_doc` plus an owner walk.
     - It compares authored anchors, and `rel:` edges as a multiset of `(owner, verb, target)`.
       The owner is the nearest authored anchor above the edge. It is not `parse_gmd`: the
       toolkit has no refmatrix import, and the parity gate keeps the two anchor sets equal.
     - Every dropped anchor must be named by `--drop-anchor`. Every dropped edge must be named by
       `--drop-edge`, in the form the refusal prints: `#<owner> rel: <verb> -> <target>`.
     - Naming an item the replace keeps is refused.
     - `[[…]]` mentions that are dropped or added are reported, not refused.
5. **Lint.** The sibling `lint.py --reconcile` runs as a subprocess under the same interpreter,
   twice: on B0, and on a candidate beside the file.
   - The candidate is `.<name>.<pid>.tmp`. It sits in the repo so lint reads the repo's config
     and corpus, and `.tmp` is outside the corpus extensions, so no watcher ingests it.
   - A finding is compared by `(severity, code, message)`, with line numbers in the message
     masked. One that the candidate has and B0 does not is new. Any new error or warning
     refuses; findings that were already there never block.
   - The one exception is a new `dangling-doc`. It goes in `lint.unjudged` and does not refuse:
     the toolkit's lint may miss a corpus the repo gate scans, such as a clone's memory dir.
   - Each run is bounded by `--lint-timeout S` (default 60 s). A timeout, an exit of 2, or
     output with no summary line is a refusal, never a clean result.
6. **Dry run** (the default). The result is `{changed, applied: false, base: <current sha>, diff,
   graph: {anchors, rels, refs: {added, dropped}}, lint: {new, unjudged}}`. `diff` is unified,
   numbered as in the file, and cut at `--max-bytes`. The candidate is removed.
7. **Apply** (`--apply`).
   - It needs `--base`: at least 12 hex characters of the current section's sha, from a get or a
     dry run. A missing `base` is refused (exit 1), after step 1. A `base` that does not match is
     refused, naming the current sha.
   - It reads the file again and refuses if the file is no longer B0.
   - It chmods the candidate to the file's mode, fsyncs it, and calls `os.replace` onto the
     resolved path. A symlink is written through and stays a link.
   - The result adds `applied: true` and `sha: <new>`.
   - An `OSError` at any step is a refusal that names it. A candidate left behind is named.

**Computed replaces (`attr set`, `view render`).** Each one builds the new section text from the
current file, then runs steps 2-5 and step 7's re-read, mode, fsync and rename. They apply by
default (`--dry-run` previews) and need no `base`, because they are never built from an earlier
read. {#d4-computed}

```text
gmd section get FILE#ANCHOR [--max-bytes N] [--json]
gmd section set FILE#ANCHOR --content-file PATH|- [--apply --base HEX]
                [--drop-anchor ID]... [--drop-edge EDGE]... [--max-bytes N]
                [--lint-timeout S] [--json]
gmd attr get  FILE#ANCHOR [KEY]
gmd attr set  FILE#ANCHOR KEY=VALUE... [--unset KEY]... [--dry-run] [--lint-timeout S]
gmd view render FILE [--dry-run]
```

- **Exit codes:** 0 written or no-op, 1 refused (the reason is printed), 2 an invocation error.
  This holds for every subcommand.
- **`--json`** on `section get|set` prints the shapes in [[#d4-read]] and [[#d4-replace]]. That is
  the input the 35.4 adapter reads; 35.4 adds `--json` to `attr get|set`.
- **`attr get`** prints the node's `key: value` lines in D2's order. With a KEY it prints the bare
  value. A KEY the node does not carry is exit 1, naming it. A 0.1 doc prints its inline pairs
  only.
- **`attr set`** rewrites only the block's lines.
  - It keeps the key order and appends new keys at the end of the block.
  - When there is no block, it creates one right after the heading, after one blank line and
    followed by one blank line.
  - A KEY that does not match D2's key shape, or a `KEY=` with no value, is exit 2. To remove a
    key, use `--unset`.
  - It refuses (exit 1):
    - a value that holds a newline;
    - an `--unset` of a key the block does not carry;
    - a 0.1 doc, with `attributes need gmd: "0.2"`.
  - A reserved key, or a key the heading's inline list already carries, is refused through
    step 5 as lint's `reserved-attr` or `attr-conflict`.
  - The dry-run result is `{changed, applied: false, diff, attrs}`. {#d4-body}

## D5. Generated views {#d5-views}

```markdown
## Queue {#queue}

<!-- gmd:view from=pop/ cols=@anchor,item,state,release head="#,item,state,release" sort=order -->

| # | item | state | release |
|---|---|---|---|
| 6c | the fix round | GREEN running | 0.94.0 |

<!-- gmd:view-end -->
```

- **Markers.** The open marker is a line `<!-- gmd:view PARAMS -->`; the end marker is a line
  `<!-- gmd:view-end -->`. Both are at column 0 and outside fences. PARAMS use SPEC §3's
  attribute-list grammar (`k=v`, or `k="v w"` when the value has a space). A section holds at
  most one view, and the view's address is that section (`doc#anchor`).
- **`from`** (required) is a comma list of paths, relative to the view doc's directory. A path
  that ends in `/` means every `*.md` file directly in that directory, taken in name order.
  Every path must resolve inside the doc's repo root, after symlinks are followed. The repo root
  is the nearest ancestor that holds a `.git` directory or file; a doc with none uses its own
  directory.
- **`cols`** (required) is a comma list of attribute keys. Three pseudo-keys are allowed:
  - `@ref`: `[[<doc id>#<anchor>]]`, where the doc id is lint's (frontmatter `id`, else `name`,
    else the filename stem);
  - `@anchor`;
  - `@title`: the heading text without its `{#…}`.
- **`head`** (optional) gives header labels, one for each column. The default is `cols`,
  pseudo-keys written as given.
- **`where`** (optional) is a list of conditions joined by `;`, all of which must hold. A
  condition is `k=v`, `k!=v`, `k` (the key is present) or `!k` (the key is absent). Values
  compare as exact strings.
- **`sort`** (optional) is a comma list of keys; a `-` prefix sorts descending. The order is
  natural (digit runs compare as integers). A missing value sorts last. Ties keep source order.
- **Records.** A record is an anchored heading in a source doc that has attributes, in source
  order and then document order.
- **Region bytes.** Between the two markers: one blank line, the header row `| a | b |`, the
  separator `|---|---|`, one row per record, and one blank line. In a cell, `|` is written as
  `\|`, and a missing value is an empty cell.
- **What lint checks.** Lint renders every view and compares it with the region byte for byte.
  It reports:
  - `stale-view`: names the first line that differs, with `run: gmd view render <file>`.
  - `view-unclosed`: an open marker with no end marker.
  - `view-bad-param`: an unknown parameter, a missing `from` or `cols`, or `head` and `cols` of
    different lengths.
  - `view-source-missing`: a `from` path that does not exist.
  - `view-source-outside`: a `from` path outside the repo root.
  - `view-empty-source`: a `from` path that yields no record before `where` runs. A scope that
    has lost its sources must not read as clean. An empty result after `where` is legal.
  - `view-duplicate`: two views in one section.
  - `view-no-anchor`: a view whose nearest heading has no anchor, or that comes before the first
    heading. It would have no address.
  - `needs-0.2`: a view marker in a 0.1 doc (D1).
- **Where the code lives.** The renderer is in `lint.py`, and `section.py` imports it. `lint.py`
  imports no sibling module, so the gate's file set (`tests/test_gmd_gate_tree.py`) is unchanged.
  No command named in a doc ever runs. {#d5-body}

## D6. GMD's canonical home {#d6-home}

- **The home.** `~/claude_tools/gmd` is canonical for SPEC, PRIMER, the toolkit and its gate
  test (`scripts/test-lint-gates.py`). The user's global GMD rules, the memory lint hook and
  save-state all run it, and the lanes clone it (`scripts/lane-gmd-sync.sh`).
- **The mirror.** Refmatrix's `tools/gmd/` and `docs/gmd/{SPEC,PRIMER}.md` are a pinned copy of
  it.
  - **Exact files:** `lint.py`, `slice.py`, `audit.py`, `migrate_memory.py`, `section.py`.
  - **Localized files:** `init.py`, `lint-memory.sh`, `gmd`, `SPEC.md` (its id), `PRIMER.md`.
- **The manifest** is a new plain-text file, `tools/gmd/UPSTREAM`. Its first line is `sha <40
  hex>`. Then each mirrored file has one line: `<local path> <upstream path> exact`, or `<local
  path> <upstream path> localized <upstream blob id> <local sha256>`. Paths are relative to the
  two repo roots. `#` lines are comments.
- **The check.** The new `scripts/check-gmd-vendor.py` (stdlib only) reads the upstream repo at
  `$GMD_UPSTREAM`, else `~/claude_tools/gmd`. It exits 0 on a match, 1 with one line for each
  finding, and 2 when it cannot run: no upstream repo, a pinned sha the repo lacks, or a manifest
  it cannot parse. A missing upstream is a failure, never a skip. Its findings:
  - an `exact` file's bytes differ from `git show <sha>:<upstream path>`;
  - a `localized` file's recorded hashes no longer match, on either side;
  - a file `git ls-files tools/gmd` tracks is not in the manifest;
  - upstream `main` holds a different blob for a mirrored file than the pin does (upstream moved
    it, so re-vendor).

  It runs in the suite (A7) and in the lead's re-vendor step, not in `lint-gmd.sh` (Q6). `audit.py`
  is re-vendored in this task.
- **Order of edits.** A change lands upstream first:
  1. GREEN commits the toolkit half in a littlebig clone of the upstream repo.
  2. The lead fast-forwards `~/claude_tools/gmd` and runs `scripts/lane-gmd-sync.sh`.
  3. The refmatrix branch re-pins.

  No agent writes to `~/claude_tools/gmd` (L342; green-311's brief).
- **Recorded.** SPEC §1 states the home and the mirror. No ADR is needed: SPEC is GMD's normative
  document, and the check enforces the home. {#d6-body}

## Slices and files {#files}

There is one RED and one GREEN. GREEN builds in the order A, B, C; each slice's RED rows are
named below.

- **A, the format core** (35.3 needs it): D1, D2, D6, and `gmd attr get` (the first part of
  the new `section.py`).
  - Upstream, then mirrored: `lint.py`, `gmd`, `SPEC.md` (§1 home, §2 versions, §3
    `anchor-on-attr`, new §3a attributes, §11 an indexer extracts attributes, §14), `PRIMER.md`,
    `scripts/test-lint-gates.py`.
  - Refmatrix: `src/refmatrix/ingest_gmd.py` (`parse_gmd` attributes, meta key order),
    `scripts/check-gmd-parity.py`, new `tools/gmd/UPSTREAM`, new `scripts/check-gmd-vendor.py`,
    `tools/gmd/audit.py`.
- **B, sections** (35.4 needs it): D3, D4. In `section.py`: `section get|set` and `attr set`,
  plus SPEC's new §6a extent and §6b write contract.
- **C, views** (35.3 needs it): D5, in `lint.py` and `section.py` (`view render`), plus SPEC's new
  §10a.
- **Tests:** a new `tests/test_gmd_attributes_sections_views.py`, and attribute-parity rows added
  to `tests/test_gmd_anchor_parity.py`.
- **Not changed:** `store.py`, `daemon.py`, `verbs.py`, `cli/`, the hooks, and the gate-file list
  in `scripts/lint-gmd.sh`. {#files-body}

## What 35.3 and 35.4 take from this {#downstream}

- **35.3 (records and views).**
  - It uses attribute blocks as the record form, `gmd attr set` for a one-field edit, and
    lint-checked views. A view whose `head=` keeps today's header leaves the `checks.
    _table_rows` readers (OPEN.md, the registry) unchanged.
  - Of the readers, only `scripts/pop-drift.py` needs a look: a view keeps the sha prefixes only
    if a shown column holds them. `brief.py`'s `_WORKFLOW_NODE_RE` also needs one: record doc
    ids must match it, for example `plan-of-plans/<row>`.
  - Nothing reads a row in `handoff.py`, `context.py` or `pop-in-commit` ([[#found-readers]]).
- **35.4 (the verb).** 35.4 is POP row 1s, and Q1 is (a) (L536). Its spec,
  [[task-35.4-section-verb]], keeps 1s D2's doc-id resolution and D5's scope, and wraps
  `section.py --json` instead of building D3 and D4 again.
  {#downstream-body}

## RED tests {#red}

These run through the toolkit's CLI (`python3 tools/gmd/lint.py`, `tools/gmd/gmd …`), through
`scripts/lint-gmd.sh` on a `tests/gmd_gate_tree.py` checkout, and through `rmx ingest-gmd` on a
`rmx_sandbox.short_root` store. No live store is touched. The fixture docs are `gmd: "0.2"`
unless a row says otherwise.

| # | slice | test | asserts | E at HEAD |
|---|---|---|---|---|
| A1 | A | `test_attribute_block_is_read_on_an_anchored_heading` [block only, inline only, both, a `rel:` inside the block, a value with a link and inline code] | `gmd attr get f#x` prints the merged pairs in D2's order (inline, then block); `gmd attr get f#x state` prints the bare value; an absent KEY exits 1 naming it; lint passes, and the value's link resolves | `gmd: unknown subcommand 'attr'` |
| A2 | A | `test_attribute_errors_are_named` [run-on line, duplicate key, reserved `line`, inline conflict, unanchored heading, `{#y}` on an attribute line] | lint exit 1, each code named; no anchor `y` registered | lint exit 0 |
| A3 | A | `test_a_0_1_doc_reads_no_attribute_block` [A1's block-only and inline-only bodies at `"0.1"`, plus a view marker] | the block is not read (`attr get` prints nothing for it, lint 0 errors); the inline pair is read as today; the marker gives `needs-0.2` | `unknown subcommand 'attr'` |
| A4 | A | `test_unknown_gmd_version_warns` [`"0.3"`, `"2"`; `"0.1"` and `"0.2"` stay clean] | warning `unknown-gmd-version`; `--strict` exits 1 | `--strict` exit 0 |
| A5 | A | `test_store_meta_carries_attributes_under_its_own_keys` [A1's block-with-`rel:` body; an inline `line=99`] | after `rmx ingest-gmd`, the `doc#x` meta holds `state` and `next`; the `rel:` inside the block is an edge from `doc#x`; meta `line` stays the heading's line under `line=99` | `KeyError: 'state'` |
| A6 | A | `test_parity_gate_compares_attributes` (in `test_gmd_anchor_parity.py`) | the gate exits 0 and its output counts the attribute sets compared | the output has no attribute count |
| A7 | A | `test_mirror_matches_its_pin` [the real `tools/gmd`; a planted byte change in an exact file; an edit to a localized file; an unlisted tracked file; a planted upstream move of a mirrored file; a pinned sha the upstream lacks; no upstream repo] | real: exit 0; each planted mismatch: exit 1, naming the file; the last two: exit 2, naming the cause | `can't open file …check-gmd-vendor.py` |
| A8 | A | `test_toolkit_runs_on_the_system_python` [`/usr/bin/python3` (3.9.6 here): lint on a 0.2 doc, `section get`, `attr get`, `attr set --dry-run`, `view render --dry-run`] | each output and exit equals the run under the dev interpreter | `unknown subcommand 'attr'` |
| B1 | B | `test_section_get_returns_the_extent` [heading with a subsection and trailing blanks; a fenced `## Fake`; paragraph; list item with continuation and nested item; table row] | stdout is the file's bytes over D3's extent; `sha == sha256(text)`; the stderr line | `unknown subcommand 'section'` |
| B2 | B | `test_section_set_splices_only_the_section` [a plain file at mode 0640; a symlinked doc] | `--apply --base`: bytes outside the span identical; the section equals the content; mode 0640 kept; inode changed; no candidate left; a `get` returns the new `sha`; the symlink is still a link and its target holds the change | as B1 |
| B3 | B | `test_section_set_refuses_an_unnamed_graph_drop` [drop `#sub`, drop a `rel:`, move a `rel:` to another owner, an unclosed fence, rename the target, a sibling heading inside] | refused, file unchanged; the first three apply once named | as B1 |
| B4 | B | `test_section_set_refuses_a_new_lint_finding` [new `[[#nolocal]]`, malformed `rel:`, a stale view inside] | refused naming the code; a new `[[nosuch]]` applies, listed as unjudged | as B1 |
| B5 | B | `test_section_set_needs_the_current_base` [none, stale (edited after the dry run), a 12-hex prefix; content equal to the section with a stale base and with none] | none and stale refused (stale names the current sha), file unchanged; the prefix applies; equal content gives `changed: false` either way, with bytes, inode and mtime unchanged | as B1 |
| B6 | B | `test_attr_set_rewrites_only_the_block` [change, add, `--unset`, create a block on a bare heading, a value with `\|`, `--dry-run`; refused: a newline value, `--unset` of an absent key, a reserved key, a key in the inline list, a 0.1 doc; exit 2: a bad key shape, `KEY=`] | only those lines change, and a new block sits between blank lines; `--dry-run` writes nothing; each refusal is exit 1 naming its reason, file unchanged; the exit-2 cases name the key | `unknown subcommand 'attr'` |
| B7 | B | `test_every_real_pop_section_round_trips` (real input: copies of `workflow/plan-of-plans.md` and `workflow/bug_registry.md`) | for every anchored heading, `get` then `set` of the same text gives `changed: false`; the extents nest by level | as B1 |
| B8 | B | `test_section_get_refuses_what_it_cannot_address` [not GMD, `f#` (empty anchor), an unknown anchor near `one`, an anchor in a fence, `_h1`, an anchor carried twice, a CR in the file, non-UTF-8; exit 2: a missing file, a ref with no `#`] | each is refused with D3's named reason (the empty anchor lists the top-level anchors, the unknown one suggests `one`, the twice-carried one names both lines) | `unknown subcommand 'section'` |
| B9 | B | `test_section_get_is_bounded_by_max_bytes` [default on a 20 KB section, 100, 0, -1] | whole lines within the budget, `truncated`, the whole section's `bytes` and `sha`; stderr names the cut and the children; 0 reads it whole; -1 is exit 2 | as B8 |
| B10 | B | `test_section_set_dry_run_writes_nothing` | the JSON holds `diff`, `base`, `graph` and `lint`; the file's bytes, inode and mtime are unchanged; no candidate is left beside it | as B8 |
| C1 | C | `test_view_render_writes_the_record_table` [`@ref`/`@anchor`/`@title`, `head`, `where`, natural and `-` sort, a missing value, `\|`] | exact region bytes; a second render is a no-op | `unknown subcommand 'view'` |
| C2 | C | `test_lint_reports_view_faults` [record edited after the render, a hand edit inside the region, unclosed, unknown param, `head` and `cols` lengths differ, missing source, source outside the repo, a source through a symlink that leaves the repo, a source with no record, two views in one section, a view under an unanchored heading, a view before the first heading] | each code from D5; exit 1 | lint exit 0 |
| C3 | C | `test_a_view_of_the_open_findings_reads_as_the_table` (real input: today's OPEN.md rows as 0.2 records) | the rendered region with `head=` equal to the current header gives the same `(id, level)` pairs through `checks._table_rows` as the current file | `unknown subcommand 'view'` |

{#red-table}

## Guards and mutants {#mutants}

- **G1 `test_0_1_corpus_reads_unchanged`.** Over the real scope of `scripts/lint-gmd.sh`, plus a
  planted 0.1 doc that has an attribute-shaped block after an anchored heading:
  - no 0.1 node has a block attribute: its attributes equal its inline list, as before;
  - no 0.1 doc gets a code from D2 or D5;
  - the planted doc's lint output equals the base-sha lint's output (`git show <base>:tools/gmd/
    lint.py`).

  G1 passes at HEAD. It exists to kill mutant 1.
- **Mutants GREEN kills:**
  1. attributes read whatever the version (A3, G1);
  2. a run-on line ends the block silently (A2);
  3. attributes written into meta after the structural keys (A5);
  4. parity compares anchors only (A6);
  5. the mirror check skips localized files (A7);
  6. the extent ends at a heading of any level (B1);
  7. the graph diff covers the span only (B3, the fence case);
  8. lint judged by its exit code (B4);
  9. apply skips the base check (B5);
  10. an empty source renders an empty table (C2);
  11. a lexical sort (C1);
  12. an unescaped `|` (C1).

  Mutants 13-15 are in [[#amend-l546-mutants]]. Restored at L550:

  16. no chmod before the rename (B2);
  17. the rename replaces a symlink instead of writing through it (B2);
  18. the no-op check runs after the base check (B5);
  19. syntax or API newer than Python 3.9 in `section.py` (A8).
- **Untested, by design.** No test covers step 5's refusal of a lint that times out, exits 2 or
  prints no summary. It would need a fake `lint.py`, and `section.py` imports the real one. The
  lead reads that path in the merge review.
- **Live check.** In its clone, GREEN:
  - runs `gmd section get workflow/plan-of-plans.md#queue-notes`;
  - on a scratch 0.2 copy, turns two POP rows into records and runs `attr set` and then
    `view render`;
  - reports the bytes each call read against the whole POP's size at its sha;
  - reports the time `section set` takes on the POP. {#mutants-body}

## Risks {#risks}

1. **Prose in a doc bumped to 0.2 can read as attributes.** The bump is deliberate (D1), only the
   block right after an anchored heading is read, and `attr-block-run-on` names a half-match.
2. **The two parsers can drift on attributes.** D2's parity gate covers it, and mutant 4 proves
   the gate can fail.
3. **A view can go silently empty when its sources move.** `view-empty-source` catches it.
4. **The upstream-first order can stall GREEN's lane.** D6 names the lead's step, which has to
   come before GREEN's lane run.
5. **The mirror check reds an unrelated suite when upstream moves a mirrored file.** This is
   intended, because that is the drift. A re-vendor is a copy plus a manifest line.
6. **1s is approved (L468).** Q1 asks before 35.4's spec moves.
7. **`lint --reconcile` time on a large doc is unmeasured.** The live check measures it.
8. **Plain CommonMark renders an attribute block as one paragraph.** This is accepted: agents
   read the source, and Obsidian shows the line breaks.

Each decision was checked against these risks (spec-lessons `#i-decision-against-risks`); none
contradicts them. {#risks-body}

## Questions {#questions}

- **Q1.** Does the write contract live once, in `tools/gmd/section.py`, with 35.4 being row 1s,
  whose verb becomes resolution, scope and an adapter (this amends 1s D1, D3, D4, Q-b and Q-g)?
  **(a, rec)** yes; (b) two implementations with a parity test; (c) the toolkit gets only `get`,
  `attr` and `view`, and replace stays 1s's.
- **Q2.** Where is GMD's home? **(a, rec)** `~/claude_tools/gmd`, with refmatrix as a pinned
  mirror under `check-gmd-vendor.py`; (b) refmatrix, with `~/claude_tools/gmd` as a deploy copy.
- **Q3.** Should attributes be read only in `gmd: "0.2"` docs? **(a, rec)** yes, so a 0.1 doc's
  graph cannot change; (b) in every doc.
- **Q4.** What owns an attribute block? **(a, rec)** the anchored heading only (records are
  sections, as the store's `rel:` owner is); (b) any anchored block.
- **Q5.** How are views rendered? **(a, rec)** as declarative record tables that lint renders
  itself, so no command named in a doc runs; (b) the marker names a command (that would need an
  allow-list, like recall-checks).
- **Q6.** Where does the mirror check run? **(a, rec)** in the suite and in the lead's re-vendor
  step, not in `lint-gmd.sh` (the gate needs no upstream checkout); (b) in the gate too.
- **Q7.** What severity is `unknown-gmd-version`? **(a, rec)** a warning (refmatrix's strict gate
  fails on it); (b) an error everywhere.
- **Q8.** Does a record edit re-render its views? **(a, rec)** no; the gate's `stale-view` names
  the stale views, and 35.3 decides on auto-render; (b) `attr set --render VIEWDOC`.
  {#questions-list}

## Amendments at approval (L536, 2026-12-07) {#amend-l536}

- **Q278 amended:** a `gmd-view` command (also `lint-gmd.sh --view <doc>`) prints a doc with its
  views rendered, by the same renderer lint compares against; it writes nothing. {#amend-gmd-view}
- **Folded in (Q282):** branch-aware lint (resolve links against the target branch and
  `master`; bug-249's shape). The GMD-edit node check is D4's graph diff. {#amend-folds}

## Amendments from 35.3 (L546, 2026-12-07) {#amend-l546}

rel: derives-from -> [[ledger-rulings#rulings]]
rel: related-to -> [[task-35.3-records-and-views#needs]]

The user's answers to 35.3's questions (L546: Q307, Q309, Q310) add four items to slice C,
written here by arch-353 at the lead's request. Each lands upstream first (D6), before 35.3's
GREEN. The status stays `approved`. {#amend-l546-lead}

1. **`sort` takes the pseudo-keys `@anchor` and `@title` (Q309).** They compare naturally like
   any value; `where` still takes attribute keys only, and a pseudo-key there is
   `view-bad-param`. 35.3's records carry a gapped integer `order`, and its views sort
   `order,@anchor`: a reshuffle is one `order` edit, and the anchor breaks a tie. {#amend-sort}
2. **The record API (Q310).** `lint.py` exposes two public functions, built on the code
   `stale-view` renders with:
   - `view_sources(path) -> list[Path]`: the files every view in the doc reads, after `from`
     resolution, in source order;
   - `view_records(path)`: per view, in document order, its params and its records after
     `where` and `sort`; each record is a dict of its attributes plus `@anchor`, `@title`,
     `@ref`, `@path` and `@line`.

   `scripts/bsd-tally.py` and `scripts/pop-drift.py` load them by path, as
   `check-ledger-anchors.py` loads the linter. `lint.py` still imports no sibling. {#amend-api}
3. **`gmd view render PATH...` renders what is stale (Q307).** D4's `gmd view render FILE
   [--dry-run]` takes several paths, and a directory means every GMD doc under it, walked as lint
   walks. Only a view whose region differs from its render is written; a fresh view's file keeps
   its bytes and mtime. Each view written is one stdout line, `rendered <file>#<anchor>`. A
   refusal is named and the other docs are still rendered. With `--dry-run` the lines are
   printed and nothing is written. Exit 0 means written, no-op or a dry run; exit 1 means at
   least one refusal. Each write holds 35.4 D7's lock. This is what
   `scripts/lint-gmd.sh` runs by hand before it checks ([[task-35.3-records-and-views#d6-lint]]);
   `lint.py` itself stays read-only, and the commit-time gate runs no render. 35.3 adds
   `tools/gmd/section.py` to the gate's `gate-file` list, so `#files`' "gate-file list
   unchanged" holds for 35.0 alone. {#amend-render}
4. **A reading SPEC §10a states:** a view belongs to its nearest heading, so a section and its
   subsection each own one (the POP's `#plans` and `#standalone`). {#amend-nearest}

| # | slice | test | asserts | E at HEAD |
|---|---|---|---|---|
| C4 | C | `test_view_sort_takes_order_then_anchor` [`sort=order,@anchor`: two records with one `order`, a record with no `order`, anchors `7a` and `29b`; `sort=@title`; `where=@anchor`] | rows by `order`, a tie by natural anchor (`7a` before `29b`), the record with no `order` last; `@title` sorts; the `where` gives `view-bad-param` | `gmd: unknown subcommand 'view'` |
| C5 | C | `test_view_records_are_what_the_render_shows` [`lint.py` loaded by path; one doc with two views over one directory, split by `where`] | `view_records` gives each view's records in its rendered row order, with `@path` and `@line`; `view_sources` lists the directory's files; a record outside both `where`s is in neither | `AttributeError: module 'lint' has no attribute 'view_records'` |
| C6 | C | `test_view_render_renders_only_the_stale_views_under_a_dir` [a tree with one stale and one fresh view doc, and one doc whose file changes between the read and the write; the same tree with `--dry-run`] | the stale view is written and named; the fresh doc's bytes and mtime are unchanged; the changed doc is refused and named, exit 1, the rest rendered; a second run prints nothing, exit 0; the dry run names the stale view and writes nothing | `gmd: unknown subcommand 'view'` |

{#amend-l546-red}

Mutants GREEN kills: 13, a pseudo-key in `sort` ignored (C4); 14, `view_records` ignores `where`
or `sort` (C5); 15, the directory render rewrites a fresh view (C6). {#amend-l546-mutants}

## D7. Branch-aware lint (L536's fold) {#d7-branch-lint}

rel: specifies -> [[#amend-folds]]
rel: derives-from -> [[finished-bugs#bug-249]]

**Why.** A doc on a task branch that links a doc master gained after the branch's base fails the
branch's gate. In bug-249, a summary cited a ch-bsd report that was on master only, and the
fix was to turn the edge into prose. The link is valid once the branch merges. Today the only
choices are to drop the edge or to merge master into the branch. {#d7-why}

### The decision {#d7-decision}

1. **`lint.py --against REF` resolves against the merge result.** For resolution only, it adds
   the GMD docs of the tree that merging REF into HEAD would give (`git merge-tree --write-tree
   REF HEAD`).
   - **Which docs.** It takes `git diff --name-status -z --no-renames HEAD <tree>`, limited to
     `*.md` and `*.gmd` under the scanned targets and the `--scope` paths.
     - An added or modified path's blob replaces the working-tree file of that path in the
       resolution table.
     - A deleted path leaves the resolution table.
     - Every other path resolves against the working tree, so uncommitted edits count as they do
       today.
   - **Issues.** Each scanned file's own issues are still read from the working tree. Only
     cross-doc resolution changes.
   - **Effect.** A link to a doc master added resolves. A link still fails if it names a doc
     either side deleted, or an anchor master removed. This is the merge result, not the union
     of the two sides (Q9).
   - **Summary line.** It gains `against <REF> <12 hex>: +a ~m -d docs, <k> refs resolved only
     there`.
   - **Exit 2, naming the cause:**
     - REF does not resolve;
     - the cwd is not in a git checkout;
     - git is older than 2.38, which has no `merge-tree --write-tree` (on this machine, git on
       `PATH` is 2.54 and `/usr/bin/git` is 2.50.1);
     - `merge-tree` fails for a reason other than a conflict.
   - **A conflict** (`merge-tree` exit 1). No merge-tree doc is used. One stderr line names the
     count of conflicted paths and up to 3 of them, and the summary says `against <REF>: off
     (conflict)`. The verdict is the working tree's (Q11).
   - **Where the flag lives.** `--against` is a generic flag of the canonical toolkit, so D6's
     order applies (upstream first, then mirrored). Like the rest of the toolkit, it is stdlib
     only and runs on Python 3.9.
2. **`scripts/lint-gmd.sh` picks REF.**
   - **`GMD_LINT_AGAINST` set:** its value is REF, and an empty value turns the step off.
   - **Otherwise, the target.** The target repo is the last checkout along the local origin
     chain, printed by `scripts/gmd_memdir.py --target <root>`. This is the memory-dir walk:
     local origins only, at most 5 hops, a cycle stops it; run in the dev tree, it prints the
     dev tree. The target branch is `.gmd/config.yml` `target_branch:`, default `master`.
   - **The target repo is the checkout itself:** REF is the local target branch.
   - **Otherwise the gate fetches** (Q10): `git fetch --quiet --no-tags <target repo>
     +<branch>:refs/gmd-lint/target`, bounded at 10 s, and REF is `refs/gmd-lint/target`. The
     fetch moves no branch and no remote-tracking ref.
   - **HEAD already in REF** (`merge-base --is-ancestor HEAD REF`): no `--against` is passed.
     On master the gate is unchanged.
   - **Fallbacks.** In each case below, one stderr line names why, and lint runs without
     `--against`, which is today's gate:
     - the walk fails;
     - the target repo has no target branch;
     - the fetch fails or times out.
3. **Who gets it.**
   - The commit check (`scripts/checks/gmd-lint.sh`) runs `lint-gmd.sh`, so it gets the step.
   - The parity and ledger steps are unchanged.
   - `section.py`'s lint step (D4 step 5) does not pass `--against`, because a new `dangling-doc`
     there is already unjudged. {#d7-decision-list}

### Acceptance criteria {#d7-acs}

Every fixture is a real git repo under a short `mkdtemp()` root. There is no fake git and no live
store. The tests extend `tests/test_gmd_lint_requires_version.py`, the gate's file.

| AC | test | asserts | E at HEAD |
|---|---|---|---|
| L1 | `test_against_resolves_a_link_to_a_doc_only_on_the_target` (bug-249's shape: master gains `bsd-r.md` with `{#f1}` after the branch's base; the branch's summary links `[[bsd-r]]` and `[[bsd-r#f1]]`) | `lint.py --against master <summary>` exits 0, and its summary says `+1 ~0 -0 docs, 2 refs resolved only there`; without `--against`, exit 1 with `dangling-doc` | exit 1, `dangling-doc` (the flag is read as a missing path) |
| L2 | `test_against_resolves_against_the_merge_result` [the branch deletes `x` and keeps a link to it; master deletes `y`, which the branch links; master removes `z#a`, which the branch links; master adds `z#b`, which the branch links; an uncommitted edit adds `w#c`, which the branch links] | `x` and `y`: `dangling-doc`; `z#a`: `dangling-anchor`; `z#b` and `w#c` resolve | as L1 |
| L3 | `test_against_refuses_what_it_cannot_use` [a REF that does not resolve; a target outside any checkout; a conflict in a GMD path] | the first two: exit 2 naming the cause; the conflict: the working tree's verdict, a stderr line naming the path, and a summary saying `off (conflict)` | as L1 |
| L4 | `test_the_gate_lints_a_clone_branch_against_the_dev_tree` (through `scripts/lint-gmd.sh`: a `gmd_gate_tree` checkout as the dev tree, a clone made from it, and a clone of that clone; the dev tree's master gains the cited report after both clones exist) | exit 0 in both clones; stderr names the target repo and REF; `refs/gmd-lint/target` equals the dev tree's master; every branch and `origin/*` ref is unchanged; in the dev tree on master, no `--against` is passed and the output is as today | exit 1, `dangling-doc` |
| L5 | `test_the_gate_falls_back_loudly` [`GMD_LINT_AGAINST=` (empty); a target repo with no `master`; a target repo the fetch cannot read] | one stderr line for each, naming why; lint's verdict without `--against` | no such line |
| L6 | `test_the_target_walk_is_the_memdir_walk` [`gmd_memdir.py --target`: the dev tree, a clone, a clone of a clone, a cycle, a 6-hop chain] | prints the dev tree for the first three; the cycle and the bound stop the walk and are named | exit 2, usage error |

{#d7-ac-table}

**Mutants GREEN kills:**

21. the union of both sides is used instead of the merge result (L2);
22. the fetch moves a branch or an `origin/*` ref (L4);
23. a conflict is read as a clean resolution with no line (L3);
24. `--against` is passed on master (L4);
25. a fallback is silent (L5);
26. the walk ignores the hop bound (L6). {#d7-mutants}

### Files {#d7-files}

- **Upstream, then mirrored:** `tools/gmd/lint.py` (`--against`, and its docstring).
- **Refmatrix:**
  - `scripts/lint-gmd.sh`: the choice of REF, the fetch, the flag;
  - `scripts/gmd_memdir.py`: `--target`, on the existing walk functions (`_origin_url`,
    `canonical_origin`, `_not_a_checkout`, `BOUND`), so there is no second copy of the walk;
  - `tests/test_gmd_lint_requires_version.py`.
- **No change:** the gate's `gate-file` list (both scripts are already declared) and
  `.gmd/config.yml` (`target_branch` defaults to `master`). {#d7-files-body}

### Risks {#d7-risks}

1. **Time.** The commit check already ran past its 3.2 s budget in this clone (on the merge of
   `8985f393`). The local fetch and the `merge-tree` add to that. GREEN times the gate in a clone
   with and without the step and reports both. If it does not fit, the lead decides.
2. **A link that resolves only on the target can pass on the branch.** If the target loses the
   doc before the merge, the branch's next gate run (a fresh fetch) or the merge commit's check
   on master names it.
3. **Uncommitted edits.** An uncommitted edit to a path that master also changed resolves
   against the merge tree's version of that path.
4. **The fetch writes into the clone:** objects and one private ref, nothing else. A clone's
   `origin/*` refs stay where its owner left them.
5. **Lane slots.** A slot whose origin chain it cannot read falls back, with L5's line, and its
   repo-scope test behaves as it does today. The release suite runs on master, where the step
   is off.

Each decision was checked against these risks; none contradicts them. {#d7-risks-body}

### Questions for the lead {#d7-questions}

- **Q9.** Should lint resolve against the merge result of REF into HEAD, or the union of both
  sides? **(a, rec)** the merge result: a link to a doc either side deleted, or to an anchor
  master removed, still fails; (b) the union (L536's wording), where a doc on either side
  resolves, including one the merge deletes.
- **Q10.** May the gate fetch the dev tree's master into a clone? **(a, rec)** yes: into the
  private ref `refs/gmd-lint/target`, from local origins only, within 10 s; (b) no: use
  `origin/master` as the clone has it. Under (b) the ref is stale until someone fetches, so
  bug-249's shape still fails.
- **Q11.** What happens on a merge conflict in a GMD path? **(a, rec)** fall back to today's
  resolution, with one named line; (b) fail the gate until master is merged into the branch.
  {#d7-questions-list}
