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
> built first · **approved (L536)**, amended by L546 and after the L552 review
> ([[spec-gaps-2026-12-07#t350]]) · D7 settled by L556 ([[#d7-settled]]) · amended by L569
> (A1: relational fields are attributed edges, [[#d2-edges]]), by A2 and A3 (commit targets and
> record schemas, the lead's answers to A1's asks) and by L570 (the file is the source,
> [[#d2-source]]) · edge attributes settled by L574, amended by L575 ([[#d2-edges-agreed]]).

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

**Why.** 0.2 adds syntax that re-reads text a 0.1 doc already holds (an attribute line looks like
prose). A version gate is what keeps the graph of the 1,911 docs the store ingests today unchanged
by construction. {#d1-why}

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

**Why.** A record needs its fields without a table. A field must be a node attribute that both
parsers read the same way, or a view, the store and a reader would each see a different record.
A field that names another node is a relation, and a relation is an edge with its own attributes
(L569: "we should have atached the attributes to the edges"), so it is queried as graph, not
parsed out of prose. {#d2-why}

```markdown
## Row 6c: the fix round {#6c}

state: GREEN running
next: the lead's merge read
rel: ships-in -> [[pop/releases/0.94.0]]
rel: refs -> [[task-6d#red]]
rel: derives-from -> [[ledger-rulings#rulings]] {row=L531}
rel: worked-by -> [[agent-brief-green-6d]]
rel: head -> [[commit:95e9c42b]]
rel: depends-on -> [[#6b]]

Prose, if any, after a blank line.
```

- **Intrinsic or relational (L569).** A field is **relational** when its value names another
  node: a doc, a section, a record, a release, an agent, a row of a ledger or registry, a
  commit (`[[commit:<sha>]]`, [[#d2-edges-commit]]). A relational field is an edge,
  `rel: <verb> -> <target> {attrs}` ([[#d2-edges]]), and what qualifies the relation (which
  items, a table row, a reach) goes in the edge's attributes. A field is **intrinsic** when it
  describes the node itself: its state, next step, order, title text, a date, a severity.
  **Only intrinsic fields are node attributes**, and a declared kind's schema enforces it
  ([[#d2-edges-schema]]). A `[[…]]` inside an intrinsic value's prose stays a mention (as in a
  `state` that cites what it waits on).
  {#d2-intrinsic}

- **Attribute line:** `^([a-z][a-z0-9_-]*): [ \t]*(\S.*?)[ \t]*$` at column 0, with any key
  except `rel`. The value is the text after `: `, with leading and trailing spaces and tabs
  stripped, and it is never empty. A trailing space therefore keeps a line an attribute line.
  Both parsers use this one pattern, or parity breaks.
- **Attribute block.** In a 0.2 doc, a candidate run starts at the first non-blank line after an
  anchored heading. It runs while each line is an attribute line or a `rel:` line. A blank line,
  a heading, a fence or EOF ends it.
  - **A run with at least one attribute line is the block.** If a non-blank line of any other
    shape comes before the run's end, lint reports `attr-block-run-on`, so a mistyped key
    (`Next:`) never turns silently into prose.
  - **A run of `rel:` lines only is not a block,** and the line after it is not judged. A
    `{#root}` heading followed by `rel:` lines and then prose with no blank line between them,
    as many docs have today, reads exactly as it does in 0.1.
  - **A one-line first paragraph in the attribute shape is an attribute.** `note: see below`
    right after an anchored heading becomes the attribute `note`. A two-line paragraph that
    starts that way is `attr-block-run-on`. The task that bumps a doc lists what the bump
    created (risk 1).
  - A `rel:` line inside the block stays an edge of the heading, as it is today.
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
  - `reserved-attr`: in a block, one of `id`, `rel`, `alias`, `aliases`, `doc`, `anchor`,
    `level`, `line`, `gmd_node`; in the inline list, the same keys except `alias`. These are the
    store's own meta keys (the store bullet below) and the syntax words.
  - **Inline `alias=[…]` stays SPEC §3's alias form.** It goes to the node's aliases, never to
    its attributes, so a 0.2 doc still declares an alias that way (as
    `docs/gmd-migration-guide.md:187` does). A block cannot declare one.
  - `anchor-on-attr`: a `{#…}` on an attribute line. Like a `rel:` line, an attribute line is
    not a block. Neither lint nor `parse_gmd` registers an anchor there. `slice.py` registers
    heading anchors only, so it registers none there either and needs no change. Upstream's
    gate test compares slice's heading anchors with lint's, and attribute lines do not touch
    them.
- **The parsers.** A node's attributes are its inline ones plus its block ones.
  - Lint keeps them per anchor (`Doc.attrs`). Today lint only substring-tests `external=true`.
    It now parses the inline list with `parse_gmd`'s exact grammar, `_ATTR_LIST_RE`
    (`([a-zA-Z_][\w-]*)=("[^"]*"|\[[^\]]*\]|\S+)`): quotes are stripped, and `alias=[…]` is
    taken out into aliases. A6's parity and G1's "equals its inline list" hold only with that one
    grammar. Inline keys may be upper-case or `_`-led; block keys may not.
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

## D2b. Edge attributes (L569) {#d2-edges}

rel: related-to -> [[plan-36-context-exposure#tasks]]

**Why.** L569 puts a record's relations on edges, and an edge carries its qualifiers as
attributes. SPEC §5 has always allowed a trailing `{...}` on a `rel:` line, but neither parser
keeps it: lint reads only the verb and the target, and the bridge drops the rest (`_REL_RE`
keeps both and nothing else). 35.0 decides how edge attributes are written, linted and parsed.
Plan 36's 36.8 decides how the store keeps them, in arch-360's ADR (36.0); the syntax below was
agreed with arch-360 ([[#d2-edges-agreed]]). {#d2-edges-why}

- **Syntax.** The `{...}` is read with the one attribute-list grammar that inline node
  attributes use: `_ATTR_LIST_RE`, `([a-zA-Z_][\w-]*)=("[^"]*"|\[[^\]]*\]|\S+)`, with quotes
  stripped. Values are strings, with no YAML typing. For example:

  ```text
  rel: ships-in -> [[pop/releases/0.94.0]] {items="bug-585, 34.1" since=2026-12-07}
  ```
- **Version.** Edge attributes are 0.1 syntax, so both parsers read them in every doc. Lint
  checks them only in 0.2 docs, so a 0.1 doc lints as it did (G1). Forty `rel:` lines in 24 docs,
  all 0.1, write a colon form instead (`{ruling: "L130"}`, `{bug: "bug-196"}`), which both
  parsers read as no attributes. 35.0 rewrites them ([[#d2-colon-rewrite]]).
- **Several targets on one line** (`rel: v -> [[a]] [[b]] {k=v}`) give one edge per target, each
  with the same attributes.
- **Identity.** An edge is `(owner, verb, target)`, where the owner is D4 step 4's: the nearest
  anchored heading above the line, or the doc root. Attributes are not part of identity, so a
  changed attribute is not a dropped edge (D4).
- **A table row with no anchor of its own** is targeted through its table's anchor plus a `row`
  attribute (L574 (5)). Two corpus lines already do this; 34 colon-form lines name a row under
  other keys (`ruling`, `bug`, `bugs`, `rows`), which the rewrite renames to `row` (L575)
  ([[#d2-colon-rewrite]]). Several rows of one table on one owner are **one** edge, with one
  `row` attribute holding a comma-separated list. Two edges would share the identity
  `(owner, verb, target)`, which the store keys one edge on, and a 0.1 doc's duplicate keeps only
  its first line (L574 (3)):

  ```text
  rel: derives-from -> [[ledger-rulings#rulings]] {row=L513}
  rel: implements -> [[ledger-rulings]] {row="L312, L313"}
  ```

  `row` is a facet (`edge_facets`, [[#d2-edges-schema]]). 36.8 splits its value on commas into
  one cell per listed row, so a query can name one ruling (L575).
- **Errors (0.2 docs only):**
  - `bad-edge-attrs`: the braces do not parse whole, meaning some text inside is neither an
    attribute nor whitespace (the colon form included);
  - `duplicate-edge-attr`: a key twice in one `{...}`;
  - `duplicate-edge`: one `(owner, verb, target)` on two lines of a doc;
  - `bad-edge-weight`: a `weight` that is not a decimal number. No edge key is reserved, and
    `weight` is the one with a meaning (L574). Under 36.8 an explicit `weight=` overrides the
    doc's authority weight (`_authority`) for that edge only, and `link_attrs` keeps the verbatim
    string, so `entity_links.weight` stays a derived column (L574 (2)).
- **The parsers.**
  - Lint's `Doc` gains `rel_attrs`, a dict from the `rel:` line's number to its attributes. Each
    rel also gains its owner: the owner walk moves into `parse_doc`, so section.py's graph diff
    and `duplicate-edge` use one walk.
  - `parse_gmd`'s `GmdNode` gains the same `rel_attrs` dict. It is a dict keyed by line, not a
    fourth tuple field, because two readers unpack the `(line, verb, target)` triple
    (`ingest_gmd.py:2195`, `scripts/check-rel-landing.py:97`).
  - The bridge parses the attributes and drops them until 36.8 stores them in plan 36's ADR
    0009 table `link_attrs`, one row per attributed edge, which 35.0's records and plan 36's
    items share. 36.8 reads `GmdNode.rel_attrs` and needs nothing else from 35.0.
  - `slice.py` keeps its own `rels` and is not changed: it never read the attributes.
- **Parity.** `scripts/check-gmd-parity.py` compares lint's and `parse_gmd`'s attributes per
  `rel:` line. A disagreement is `[edge-parity] <file>:<line>: lint {…} ingester {…}`, and the
  summary adds `edges: <n> attribute sets compared`. This is parser parity and never opens a
  store; L570's store check is D2c's ([[#d2-source]]).
- **Settled by the lead (A2, A3):** a commit is a target node ([[#d2-edges-commit]]), and a
  per-kind schema keeps node attributes intrinsic ([[#d2-edges-schema]]). {#d2-edges-body}

### The colon-form rewrite {#d2-colon-rewrite}

Forty lines carry qualifiers that no parser reads, so 36.8's first store would hold nothing for
them. Lint's new codes cannot catch them, because they sit in 0.1 docs. 35.0 rewrites them as a
build AC (A16), on the lead's ruling that a migration AC does it, in 35.0 or in 35.3 where the
docs move to 0.2. It is 35.0's because none of the 24 docs is one that 35.3 moves to 0.2: they
are ch-bsd reports, plans, task specs, implementation summaries and two docs under `docs/`,
while 35.3 bumps the POP, `OPEN.md`, `CLOSED.md` and `releases.md`. {#d2-colon-why}

- **Census.** These are the `rel:` lines outside fences whose `{...}` tail does not parse whole
  under `_ATTR_LIST_RE`: 40 lines, all in the colon form, in 24 files, every one `gmd: "0.1"`
  (at `c738a42a`). The two lines that parse whole are the `{row=…}` lines above.
- **The rewrite.** `{k: "v", k2: "v2"}` becomes `{k=v k2="v2"}`.
  - Values stay verbatim. A value is bare when it is a run of non-space characters without `"`,
    `{` or `}`, and quoted otherwise, as `edge set` writes values (D4).
  - The row keys `ruling`, `bug`, `bugs` and `rows` become `row` (L575, amending L574 (5)).
    Every other key (`note`, `order`, `sync`, `owner`, `req`, `gate`) stays as written. A list
    value stays one attribute: `{rows: "L312, L313"}` becomes `{row="L312, L313"}`, and
    `{bug: "bug-112", gate: "fixed and reachable from master"}` becomes
    `{row=bug-112 gate="fixed and reachable from master"}`.
  - **Merge.** Lines with one `(owner, verb, target)` (D2b's identity) whose attributes other
    than `row` (after the rename) are equal become one line, at the first line's place, with the
    `row` values joined by `, ` in document order. Without
    the merge, the store would keep only the first line (L574 (3)), losing a row. The census has
    two such pairs: `task-bug185-bulk-gmd-ingest.md` lines 62-63 and
    `task-23.5-read-path-and-holder-bounds.md` lines 1157-1158. Lines with one identity
    whose other attributes differ are left and named, never merged by guess.
- **A script, not a hand edit:** `scripts/gmd-rewrite-colon-edge-attrs.py PATH...`, committed by
  GREEN.
  - It rewrites a line only when its tail parses whole as colon pairs, and only when the pairs
    the new tail parses to equal the old ones after the rename (for a merge, with the merged
    lines' row values joined).
  - Any other unparsed tail is printed, counted and left.
  - The lead re-runs it after the merge on any colon line that reached master meanwhile.
- **The class, not only the site.** Agents wrote the 40 lines by copying the form, so it would
  return. `scripts/check-gmd-parity.py` gains one check over every doc in its scope, whatever the
  version: a `rel:` tail that does not parse whole is `[edge-attrs-unread] <file>:<line>: {…}`,
  an error. This is refmatrix's gate, not lint, so G1 holds: lint's output on a 0.1 doc does not
  change. The other three edge codes stay 0.2-only. {#d2-colon-body}

### Commit targets (A2) {#d2-edges-commit}

A commit is a node, so a sha that names one is an edge target or a mention, never an attribute
value (A2, the lead's answer to A1 ask 1). {#d2-commit-why}

- **Form:** `[[commit:<sha>]]`, where `<sha>` is 8 to 64 lowercase hex characters, with no
  `#anchor`. `:` occurs in no doc id, so the form collides with nothing. Eight characters keep a
  short sha from being ambiguous; 64 admits a SHA-256 repository.
- **Where:** anywhere a `[[…]]` reference may stand: a `rel:` target, as in
  `rel: fixed-by -> [[commit:95e9c42b]]`, a body line, or an intrinsic value, where it is a
  mention.
- **Version.** The form is read only in 0.2 docs (D1). In a 0.1 doc it is what it is today, a
  reference to a doc named `commit:<sha>`, so lint reports `dangling-doc` there (G1: nothing in a
  0.1 doc changes).
- **Lint resolves it in git, existence only.**
  - The doc's repository is the nearest ancestor holding `.git`, by lint's existing walk. Lint
    runs one `git -C <repo> cat-file --batch-check` per repository per run, bounded at 5 s, with
    one `<sha>^{commit}` line per distinct ref, so a doc with many shas costs one process.
  - `dangling-commit` (error): git answers `missing` or `ambiguous`. The message names the sha,
    git's answer and the repository. The `^{commit}` peel makes a blob's or a tree's sha missing
    too.
  - `bad-commit-ref` (error): fewer than 8 or more than 64 characters, a character outside
    `[0-9a-f]`, or an anchor.
  - `commit-unchecked` (warning): the doc is outside any git checkout, `git` cannot run, or the
    batch-check fails or times out; the message names which. Refmatrix's strict gate fails on a
    warning, so an unchecked ref never reads as resolved there.
  - Reachability from master is not lint's to check. It stays `fixed-is-reachable`'s job
    (`checks.builtin_fixed_is_reachable`, R162).
  - D7's fetch into `refs/gmd-lint/target` brings master's objects into a clone, so a commit
    master holds resolves in a clone's gate too.
- **The parsers.** Both read the form, in 0.2 docs, as a commit reference and not a doc
  reference. Lint keeps it out of doc resolution; `parse_gmd` keeps it in `rels` and `refs` as
  written. D2b's parity compares it per line like any other target.
- **The bridge** never records a commit ref as a pending doc ref, which would never resolve.
  35.0's bridge links the edge or the mention to the commit node and creates that node (L575,
  amending L574 (1); ADR 0009):
  - The node is the concept `commit/<full sha>`, as `import/<module>` and `kind/<k>` are.
    Concept and entity ids share one id space, so it stands as a target like a doc node.
  - The full sha comes from the same per-repository batch-check that lint runs. The written
    prefix becomes the node's alias in the store's existing form (a variant concept linked
    `same_as`, as `add_concept` makes), so two prefixes of one commit are one node.
  - A ref the bridge cannot resolve (outside git, or git answers `missing` or `ambiguous`) links
    to `commit/<written form>`. It is counted and printed (`commit refs unresolved: <n>`), never
    silently.
- **SPEC.** The form goes into canonical SPEC §4, References, as a fourth form, upstream first
  and then mirrored (D6). {#d2-commit-body}

### Record schemas (A3) {#d2-edges-schema}

A relation written as a node attribute (`release: 0.94.0`) would render empty in its view's edge
column, and nothing would say so. A per-kind schema makes lint say so (A3, the lead's answer to
A1 ask 2). {#d2-schema-why}

- **Where.** `.gmd/config.yml` gains `record_kinds:`. Each entry maps a `metadata.node_type` to
  the node-attribute keys and the edge verbs a record of that kind may carry:

  ```yaml
  record_kinds:
    pop-row:
      attrs: [order, item, state]
      edges: [ships-in, refs, derives-from, depends-on]
  ```
- **What it checks.** In a 0.2 doc whose frontmatter `metadata.node_type` names a declared kind:
  - `schema-attr` (error): a node attribute, from a block or an inline list, whose key is not in
    `attrs`. An inline `alias=[…]` is an alias, not an attribute, and is not checked.
  - `schema-edge` (error): a `rel:` line whose verb is not in `edges`.
  - A 0.1 doc, a doc with no `node_type` and a doc of an undeclared kind are not checked.
  - A mention (`[[…]]` in prose or in an intrinsic value) is not an edge and is not checked.
  - The schema says what is allowed, not what is required. A required key (35.3's `order`) is
    the kind owner's check.
- **Read strictly.** Lint's config reader is lenient today: an unparseable line yields the
  default. A schema read that way would silently become no schema, a gate that cannot fire. So
  the `record_kinds:` block has its own strict reader:
  - a kind line at two spaces, `<node_type>:`; under it, exactly one `attrs: [...]` line and one
    `edges: [...]` line at four spaces, as flow lists (`[]` allowed);
  - `bad-config` (error, naming `.gmd/config.yml:<line>`): any other line inside the block, a
    kind missing either list, a kind declared twice, or a verb in `edges` that is neither a
    recommended verb nor in `extra_verbs`;
  - the other config keys keep today's reader, and the new reader is stdlib only and runs on
    Python 3.9 (D6).
- **Facets.** The same strict reader reads `edge_facets:` (agreed with arch-360). It maps a verb
  to the attribute keys 36.8 indexes as bitmap cells (`<verb>.<key>:<value>`), one flow list at
  two spaces per verb, for example `sighted-in: [severity]`. A verb neither recommended nor in
  `extra_verbs`, a verb twice, or a line of another shape is `bad-config`. Lint gives facets no
  other meaning. Plan 36 declares its verbs' facets there, `row` included for the verbs that cite
  table rows.
- **Who declares.** 35.3 declares its record kinds, and plan 36's item kinds declare theirs in the
  same block (arch-360 told). A schema is per `node_type`, so families that share one share a
  schema. Q9 is (a): one node type per family whose allowed sets differ, five in all. The queue,
  plans and standalone families each get their own instead of sharing `pop-row`, beside
  `release` and `bsd-finding`; arch-353 names them in 35.3 D1.
- **SPEC.** `record_kinds`, `edge_facets` and the codes go into canonical SPEC as a new §3b,
  upstream first (D6). {#d2-schema-body}

### Agreed with arch-360 {#d2-edges-agreed}

Settled by L574 (the lead, 2026-12-07), one ruling for 35.0 and plan 36's ADR 0009
(`#edge-attrs`), amended by L575 (Q11 = a, Q12 = a), which takes arch-360's answers on the two
points where they differed.

- **Syntax** (agreed with arch-360). The grammar is `_ATTR_LIST_RE` with string values on one
  line; a key twice on one edge is an error; `rel_attrs` is keyed by line; relational fields
  are edges and node attributes keep the intrinsic ones.
- **Store** (agreed with arch-360). One table, `link_attrs`, holds one row per attributed edge,
  written with its `entity_links` row and deleted with it. It is shared by 35.0's records and
  plan 36's items, and built once by 36.8. The facts log's link event carries the attributes.
  35.0 stores none; the bridge fills `GmdNode.rel_attrs`.
- **Commit node** (L574 (1), L575). The concept `commit/<full sha>`, with the written prefix as
  its alias. 35.0's bridge creates it, and an unresolvable ref is counted and printed
  ([[#d2-edges-commit]]).
- **`weight`** (L574 (2)). No edge key is reserved; `weight` is the one with a meaning. An
  explicit `weight=` overrides `_authority` for its edge, and `link_attrs` keeps the verbatim
  string, so rebuild parity compares it like any key. Today no `weight=` reaches the store.
- **Bridge paths** (L574 (3)). A pending ref keeps its attributes until it lands. A `{#root}`
  edge's mirror on the doc entity carries them. A 0.1 doc's duplicate `(owner, verb, target)`
  takes its first line in document order, with the collision counted and printed. A line with
  several targets gives each the same attributes.
- **Rebuild parity** (L574 (4)). One script, 35.0's ([[#d2-source]]), run in the release live
  check (Q10). 36.8 widens it to `link_attrs`, keyed `(owner name, verb, target name)` and
  printing `[rebuild-parity] <owner> <verb> <target>: rebuild {…} store {…}`.
- **Row keys** (L574 (5), L575). `row` is the key for a table row's target. The rewrite renames
  `ruling`, `bug`, `bugs` and `rows` to `row`; a list value stays one attribute, and 36.8 writes
  one facet cell per listed row ([[#d2-colon-rewrite]]).
- **Severity** (L574). `sighted-in` takes `severity`, 35.3's name for the same value, not
  `level`.
- **Schemas and facets** (agreed with arch-360). Plan 36's item kinds declare `record_kinds`
  entries, and its verbs declare `edge_facets` ([[#d2-edges-schema]]).
- **The colon-form lines are 35.0's to rewrite** (the lead, [[#d2-colon-rewrite]]).
  {#d2-edges-agreed-list}

## D2c. The file is the source (L570) {#d2-source}

**Why.** L570, from the user: "the attributes probably should be in both places so rebuilds can
happen from the file content only". A record's attributes, node and edge, are written in its
file. The store holds a copy that the bridge derives, so a rebuild from the files reproduces the
store, and no attribute lives only in the store. {#d2-source-why}

- **Writers write files.** 35.0's writers (`attr set`, `edge set|rm`, `section set`,
  `view render`) write the file only, and the store's copy follows when the bridge syncs it. 35.0
  adds no op that writes a record attribute to the store, and 35.3's and 35.4's writers wrap
  these.
- **The bridge derives the copy.** A node's attributes go into its entity meta (D2), which each
  sync replaces whole, so a key removed from the file leaves the store at the next sync. Edge
  attributes reach the store with 36.8 (D2b). Until then the store has no copy, which is a gap,
  not a store-only attribute.
- **Out of scope.** Runtime ledgers (deliveries, the once-ledger) are logs, not attributes
  (L570). The store's own bookkeeping is not a record attribute, and none of it is in a GMD node
  entity's meta: `gmd_content_hash` and `gmd_pass2_done` are on the doc-level entity (kind
  `doc` or `memory`), and `protected` and `updated_at` are columns.
- **Two checks answer two questions.**
  - **Parser parity** (`scripts/check-gmd-parity.py`, run by `lint-gmd.sh`) asks whether lint
    and `parse_gmd` read a file the same way. It never opens a store, so it cannot answer L570
    by itself. Today it compares anchors, scope and frontmatter types, and no attribute of any
    kind, because neither parser keeps one. So the existing step does not cover edge
    attributes; 35.0 widens it to node attributes (`[attr-parity]`, D2) and edge attributes
    (`[edge-parity]`, D2b).
  - **Rebuild parity** (new, `scripts/check-attr-rebuild.py`) asks whether the store equals a
    rebuild from the files. 35.0 builds it for node attributes, which 35.0 puts in the store.
    36.8 widens the same script to edge attributes when it stores them (36.8's row names this
    check), keyed `(owner name, verb, target name)`, so there is one check, not two
    ([[#d2-edges-agreed]]).
- **The rebuild check:** `check-attr-rebuild.py --store <root> [--memory-dir DIR]... [PATH...]`.
  It is refmatrix-specific, so it lives in `scripts/` beside the parity script and runs under
  the dev interpreter.
  1. It copies the store's read snapshot (`catalog.read.duckdb`) to a temp dir and opens the copy
     read-only. It never opens a writer slot and never calls the daemon.
  2. It builds a throwaway store under a short `mkdtemp()` root from the files, through the
     production bridge: `ingest_gmd_paths`, with memory dirs ingested as the bridge ingests them
     (`as_memory=True`, `lenient=True`). No embedding runs.
  3. The scope is the PATHs given, else every GMD file that the store's tracked-files table
     lists for its project partition, plus every GMD doc entity the store holds by path (A14,
     the lead's green-350 A2: `clear_tracked_stamps` empties `tracked_files`, and `ingest-gmd`
     leaves its files untracked, red-350's spec issue 1). Each `--memory-dir` is added and goes
     to the memory partition, as the bridge sends it. A file whose mtime is newer than its
     `last_synced` (with no tracked row: than the newest `updated_at` of its entities) is stale
     in the store: it is skipped, counted and printed, never compared. Each pass keys scope,
     stale rule, rebuild and comparison by partition (bug-674). A store entity whose file is gone
     is named, counted and exits 1, never skipped (green-350's spec issue 2).
  4. It compares each GMD node entity (meta `gmd_node`) by name (`<doc id>#<anchor>`) within its
     partition, on its whole meta, as parsed JSON objects, so key order is not a difference.
     - **Compared:** every key. These are the node's attributes (D2: inline, then block) and the
       six structural keys the bridge writes, `doc`, `anchor`, `level`, `line`, `gmd_node` and
       `aliases` (the last only when the node has aliases). Each comes from the file, and none
       depends on the time or the run.
     - **Excluded:** no key. A key the store has and the rebuild lacks is `store-only`, which is
       exactly what L570 forbids, so an exclusion would hide the breach the check exists for.
     - **Not compared:** the doc-level entity (kind `doc` or `memory`, the bare doc id). Its meta
       holds the bridge's bookkeeping: `gmd_content_hash` and `gmd_pass2_done`, which
       `_write_content_hash` merges in after pass 2, and `gmd_version` and `tags`. Doc-level
       attributes are frontmatter, which D2 does not make record attributes.
     - **Census** (at `301cec47`): the bridge builds a node's meta in one place
       (`ingest_gmd.py`, the pass-1 node loop), and each sync replaces it whole. The only other
       `UPDATE … SET meta` writers in `src/` are `_write_content_hash` and the store's
       stamp-clearing `UPDATE`, and both touch doc-level entities only. A node entity therefore
       carries no time- or run-dependent key.
     - **A bridge change to node meta** reaches an unchanged file only after its content-hash
       stamp is cleared, because pass 1 skips a file whose hash matches. Until then the check
       reports that file's nodes, which is correct: the store does not equal a rebuild. The
       task that changes node meta clears the stamps at its deploy, with the store's existing
       `clear_tracked_stamps` (the daemon op `rmx reingest` uses).
  5. Each difference is one line, `[rebuild-parity] <name>: rebuild {…} store {…}`. A key or a
     node only the store has is named `store-only`; one only the rebuild has, `rebuild-only`.
     The summary is `rebuild-parity: <n> nodes compared, <s> stale files skipped`. Any
     difference exits 1. A run that compared no node says `compared none` and exits 1, so an
     empty scope never reads as clean.
- **Where it runs.** Not in `lint-gmd.sh`: a littlebig clone has no store, and the docs gate must
  not need one. It runs in the suite on throwaway stores (A14), and in the release-deploy skill's
  live check, on a copy of the dev tree's store after the deploy's sync (Q10 = a). Adding that
  step to the skill is the lead's. {#d2-source-body}

## D3. Section extent {#d3-extent}

**Why.** A tool that reads or replaces one section has to agree with every other reader on where
the section ends. 1s, 35.4 and the toolkit were three places that could each say. {#d3-why}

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
  - a file that is not UTF-8;
  - a file that holds a CR, or any other character `str.splitlines()` breaks on (`\x0b`,
    `\x0c`, `\x1c`-`\x1e`, `\x85`, U+2028, U+2029). Lint splits lines with `splitlines()`, but
    extents and hashes are byte spans on `\n`, and the graph diff maps lint's line numbers onto
    them. Such a file would make the two disagree;
  - a doc that lint does not treat as GMD (lint's own rule, memory files included);
  - an empty anchor, which names the doc's top-level anchors;
  - an unknown anchor, which names up to 5 close ids (difflib);
  - an anchor that is not addressable (the list above);
  - an anchor carried twice, which names both lines.

  35.4 passes these anchor-level reasons on verbatim ([[task-35.4-section-verb#carry]]).
  {#d3-refusals-list}

## D4. Reading and replacing: the write contract {#d4-write}

**Why.** An edit to a GMD doc is a graph mutation: `6b6a610` dropped `#next` with one stray
fence. So a tool that writes a section must prove it changed only what it was asked to change.
One implementation, in the toolkit, serves the shell, other projects and 35.4's verb. {#d4-why}

SPEC 0.2 states the contract normatively (§6b). It is implemented once, in the new
`tools/gmd/section.py`. 1s D4 is the source; it is written out here because this is now the one
place it lives. The write lock ([[#d4-lock]]) is part of the contract and is built by 35.0's
GREEN. It moved here from 35.4 D7 after the L552 review. {#d4-lead}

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
       The owner is **the store's owner** (L601, bug-673): the enclosing heading's anchor, an
       unanchored heading's auto `_hN` id numbered as `parse_gmd` numbers it, or the doc root
       before any heading.
       - `parse_gmd` attaches a `rel:` to the enclosing heading and never to a paragraph or
         list-item anchor (bug-036), and D2 keeps a `rel:` in an attribute block on its heading.
         So moving a `rel:` past a paragraph anchor under one heading is no change, and B3's
         "move" means a move under another heading.
       - An unanchored heading is NOT skipped: adding one above a `rel:` moves that edge's
         stored owner, so the gate refuses the replace and names the edge (bsd-350's probe; an
         earlier draft skipped unanchored headings, which let a stored owner move unnamed:
         350-B2). The store's rule is unchanged (G1: 8 real edges in 2 docs would move).
       - This narrows 1s D4's "nearest authored anchor", which counted paragraph anchors the
         store never uses.
       - The diff uses lint's `parse_doc`, not `parse_gmd`: the toolkit has no refmatrix import,
         and the parity gate keeps the two anchor sets equal.
     - Every dropped anchor must be named by `--drop-anchor`. Every dropped edge must be named by
       `--drop-edge`, in the form the refusal prints: `#<owner> rel: <verb> -> <target>`.
     - Naming an item the replace keeps is refused.
     - `[[…]]` mentions that are dropped or added are reported, not refused.
     - An edge's attributes are not part of its identity (D2b): a changed attribute set is
       reported in `graph.rels.changed` (the old and new attributes), never refused.
5. **Lint.** The sibling `lint.py --reconcile` runs as a subprocess under the same interpreter,
   twice: on B0, and on a candidate beside the file.
   - The candidate is `.<name>.<pid>.tmp`. It sits in the repo so lint reads the repo's config
     and corpus, and `.tmp` is outside the corpus extensions, so no watcher ingests it.
   - A finding is compared by `(severity, code, message)`. In the message, line numbers are
     masked, and so are the doc's path, the candidate's path and both basenames. Every message
     that names the file differs between B0 and the candidate (`stale-view`'s `run: gmd view
     render <file>` among them), so without the path mask a finding already in the doc reads
     as new. One that the candidate has and B0 does not is new. Any new error or warning
     refuses; findings that were already there never block.
   - The one exception is a new `dangling-doc`. It goes in `lint.unjudged` and does not refuse:
     the toolkit's lint may miss a corpus the repo gate scans, such as a clone's memory dir.
   - Each run is bounded by `--lint-timeout S` (default 60 s). A timeout, an exit of 2, or
     output with no summary line is a refusal, never a clean result.
6. **Dry run** (the default). The result is `{changed, applied: false, base: <current sha>, diff,
   graph: {anchors, rels: {added, dropped, changed}, refs: {added, dropped}}, lint: {new,
   unjudged}}`. `diff` is unified,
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

**The write lock.** {#d4-lock}

- **What holds it.** Every toolkit write (`section set --apply`, `attr set`, `edge set`,
  `edge rm`, `view render`) holds an exclusive `flock` on the *resolved* file's directory, from reading B0 until the
  rename.
  - Dry runs, `get` and `view show` take no lock.
  - A killed toolkit's lock is released by the kernel.
  - The rename is atomic, so a reader, the watcher's ingest included, sees either the old bytes
    or the new.
- **The wait.** It waits at most `--lock-wait S` (default 10 s). After that it is refused,
  exit 1, with `another GMD write holds <dir> (waited S s)`.
- **What each pair of writers gets:**
  - Two writes to different sections of one file: the second waits, reads the new B0, and both
    land, since its section's `base` still matches.
  - Two writes to one section: the second's `base` is stale, so it is refused, naming the
    current sha.
  - Two `attr set` calls on one key: the last writer wins, and each diff shows the value it
    replaced.
  - A writer that takes no lock (an editor, the Edit tool, a git checkout) is caught by step 7's
    re-read, except in the milliseconds between that re-read and the rename, where one of the
    two changes can be lost. POSIX has no compare-and-rename; this is named, not closed.
- **Why here.** 35.0 builds first in 0.94.0, C6's `view render` writes under the lock, and
  35.4's verb passes `--lock-wait` to it. The GREEN order is:
  1. 35.0 (slices A, then B with the lock, then C);
  2. 35.3 and 35.4, in either order.

  [[task-35.4-section-verb#d7-concurrency]] points here. 35.4's probe showed that a directory
  `flock` excludes a second process on APFS and HFS+, and that `os.replace` inside the locked
  directory still works ([[task-35.4-section-verb#found-race]]). {#d4-lock-body}

**Computed replaces (`attr set`, `edge set`, `edge rm`, `view render`).** Each one builds the new
section text from the
current file. It then runs steps 2-5 and step 7's re-read, mode, fsync and rename, under the
lock. They apply by default (`--dry-run` previews) and need no `base`, because they are never
built from an earlier read. {#d4-computed}

- **What `view render` refuses.** It refuses a view it cannot render, exit 1, naming the view
  and the code, and goes on with the doc's other views and the other docs. That covers a view
  with `view-bad-param`, `view-source-missing`, `view-source-outside`, `view-empty-source`,
  `view-no-anchor`, `view-duplicate` or `view-unclosed`, and every marker in a 0.1 doc
  (`needs-0.2`). Nothing is skipped silently. {#d4-render-refusals}

```text
gmd section get FILE#ANCHOR [--max-bytes N] [--json]
gmd section set FILE#ANCHOR --content-file PATH|- [--apply --base HEX]
                [--drop-anchor ID]... [--drop-edge EDGE]... [--max-bytes N]
                [--lint-timeout S] [--lock-wait S] [--json]
gmd attr get  FILE#ANCHOR [KEY]
gmd attr set  FILE#ANCHOR KEY=VALUE... [--unset KEY]... [--dry-run] [--lint-timeout S]
              [--lock-wait S]
gmd edge get  FILE#ANCHOR [VERB] [--json]
gmd edge set  FILE#ANCHOR VERB TARGET [KEY=VALUE...] [--unset KEY]... [--dry-run]
              [--lint-timeout S] [--lock-wait S] [--json]
gmd edge rm   FILE#ANCHOR VERB TARGET [--dry-run] [--lint-timeout S] [--lock-wait S] [--json]
gmd view render PATH... [--dry-run] [--lock-wait S]
gmd view show FILE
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
    followed by one blank line. When the heading is followed by a `rel:`-only run, the new
    block goes before that run, as its own paragraph; the run stays where it was and is not
    joined.
  - `--unset` of the block's last key removes the block and one of its bounding blank lines, so
    the section reads as it did before the block. `rel:` lines that were inside the block stay
    where they were.
  - On a paragraph or list-item anchor it is refused (exit 1). Attributes there use the inline
    list `{#id k=v}`, which `attr set` does not edit.
  - A KEY that does not match D2's key shape, or a `KEY=` with no value, is exit 2. To remove a
    key, use `--unset`.
  - It refuses (exit 1):
    - a value that holds a newline;
    - an `--unset` of a key the block does not carry;
    - a 0.1 doc, with `attributes need gmd: "0.2"`.
  - A reserved key, a key the heading's inline list already carries, or a key outside the
    record kind's schema is refused through step 5 as lint's `reserved-attr`, `attr-conflict`
    or `schema-attr`.
  - The dry-run result is `{changed, applied: false, diff, attrs}`.
- **`edge get`** prints the `rel:` lines the anchor owns (D2b's identity), as written, in
  document order; with a VERB, only that verb's. It reads every version (edge attributes are 0.1
  syntax).
- **`edge set`** writes one edge, `(owner, VERB, TARGET)`, with the given attributes.
  - TARGET is a `[[…]]` reference, a commit (`[[commit:<sha>]]`, D2b) included, or a URL, as
    SPEC §5 allows; anything else is exit 2.
  - An existing edge with that identity has its line rewritten: the given keys are set,
    `--unset` keys removed, the others kept in their order.
  - A new edge is a new line `rel: VERB -> TARGET {k=v …}` (no braces when it has no
    attributes). It goes at the end of the attribute block when there is one; else after the
    last line of the `rel:` run right after the heading; else in a new paragraph after the
    heading, between blank lines.
  - Each value is written bare when it is a run of non-space characters without `"`, `{` or
    `}`, else in double quotes. A value holding `"`, `}` or a newline cannot be written in the
    grammar and is refused (exit 1).
  - It refuses (exit 1): an edge on a line with other targets (it would split that line;
    `section set` does that by hand, with the drop named); a 0.1 doc, with `edges with
    attributes are written in gmd: "0.2" docs`; a paragraph or list-item anchor.
  - An unknown VERB is not refused here: step 5's lint reports `unknown-verb` as a new warning,
    which refuses unless the verb is in the project's `extra_verbs`. Step 5 also refuses a verb
    outside the record kind's schema (`schema-edge`) and a commit git lacks
    (`dangling-commit`).
- **`edge rm`** removes that one edge's line. The graph diff then finds exactly that edge
  dropped; the tool names it itself, and any other drop is refused as usual. A line with other
  targets is refused, as in `edge set`.
- **The edge tools' JSON** (`--json`, for 35.4): `edge get` prints `{anchor, edges: [{verb,
  target, attrs, line}]}`; `edge set` and `edge rm` print `{changed, applied, diff, edge}`.
  {#d4-body}

## D5. Generated views {#d5-views}

**Why.** An index table written by hand drifts from the records it indexes. A view rendered from
the records, and checked byte for byte by lint, cannot drift. {#d5-why}

```markdown
## Queue {#queue}

<!-- gmd:view from=pop/ cols=@anchor,item,state,rel:ships-in head="#,item,state,release" sort=order -->

| # | item | state | release |
|---|---|---|---|
| 6c | the fix round | GREEN running | [[pop/releases/0.94.0]] |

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

  **Edge columns (L569).** A column may name the record's edges of one verb (D2b), so a
  relation renders from the graph, not from a node attribute:
  - `rel:<verb>`: each edge of that verb the record owns, in document order, as its target as
    written on the `rel:` line, followed by ` (k=v, …)` when the edge has attributes; edges are
    joined by `, `. A record with no such edge has an empty cell.
  - `rel:<verb>.<key>`: that attribute's value on each edge of the verb, joined by `, `; an
    edge without the key adds nothing.
  - The cell is escaped like any other (`|` as `\|`). {#d5-edge-cols}
- **`head`** (optional) gives header labels, one for each column. The default is `cols`,
  pseudo-keys written as given.
- **`where`** (optional) is a list of conditions joined by `;`, all of which must hold. A
  condition is `k=v`, `k!=v`, `k` (the key is present) or `!k` (the key is absent). Values
  compare as exact strings. Edge conditions: `rel:<verb>` (the record owns at least one edge of
  the verb), `!rel:<verb>` (none), and `rel:<verb>=<target>` (an edge of the verb to that
  target, written as inside `[[…]]`, compared exactly).
- **`sort`** (optional) is a comma list of keys; a `-` prefix sorts descending.
  - The order is natural. A value splits into digit runs and other runs. A digit run keys as
    `(0, int)` and any other run as `(1, run.casefold())`. So digits sort before letters (`7a`
    before `a7`), case is ignored, and an int is never compared with a str.
  - A missing value sorts last, under a `-` key too.
  - Ties keep source order.
  - The pseudo-keys `@anchor` and `@title` are sort keys too ([[#amend-sort]]). An edge column
    is not a sort key: `sort=rel:…` is `view-bad-param`, because a record may own several edges
    of a verb and no one of them is its value.
- **Records.** A record is an anchored heading in a source doc that has node attributes, in
  source order and then document order. Its edges are the `rel:` lines it owns (D2b's
  identity), wherever they sit in its section above the next heading. `view_records`
  ([[#amend-api]]) gives each record an `@edges` list, `[{verb, target, attrs, line}]` in
  document order, so a script reads relations without parsing a rendered cell.
- **Region bytes.** Between the two markers: one blank line, the header row `| a | b |`, the
  separator `|---|---|`, one row per record, and one blank line. In a cell, `|` is written as
  `\|`, and a missing value is an empty cell.
- **What lint checks.** Lint renders every view and compares it with the region byte for byte.
  Every code below is an **error**, so it exits 1 without `--strict`:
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
- **Printing a doc with its views (`gmd-view`, L536).** `gmd view show FILE` prints the whole
  doc on stdout with each view region replaced by its render: the bytes `view render` would
  write. It writes nothing and takes no lock.
  - A doc with no view prints unchanged, exit 0.
  - A view it cannot render keeps its region as in the file. One stderr line names the view and
    its code, and the exit is 1.
  - A 0.1 doc with a marker prints unchanged, with `needs-0.2` on stderr, exit 1.
  - A file the toolkit cannot address gets D3's refusal.
  - This is slice C, RED row C7. Refmatrix's alias, `scripts/lint-gmd.sh --view <doc>`, is
    built by 35.3 D6, which already rewrites the script's argument handling
    ([[task-35.3-records-and-views#d6-body]]). It runs this command, prints its stdout, and
    exits with its code. One owner for the alias; 35.0 builds only the command.
    {#d5-view-show}
- **Where the code lives.** The renderer is in `lint.py`, and `section.py` imports it; `lint.py`
  imports no sibling module. No test checks the gate's file set any more: 2c57b794 deleted
  `tests/test_gmd_gate_tree.py`, and only the helper `tests/gmd_gate_tree.py` remains, with its
  `undeclared_sibling_imports` called by nothing. The lead's merge read checks that `lint.py`
  imports no sibling. No command named in a doc ever runs. {#d5-body}

## D6. GMD's canonical home {#d6-home}

**Why.** Two copies of the toolkit run today: the upstream one on every memory write, and the
mirror in the repo gate. Nothing kept them equal, and `audit.py` already lags. One home and a
checked pin end that. {#d6-why}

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
  1. GREEN commits the toolkit half in a littlebig clone of the upstream repo. That clone is
     made from RED's, which holds RED's upstream test cases.
  2. The lead reads the upstream diff and runs upstream's `scripts/test-lint-gates.py`
     **before** the fast-forward. The fast-forward puts the toolkit live at once: the memory
     PostToolUse hook and save-state (`handoff.py:886`) run `~/claude_tools/gmd/lint.py` on
     every memory write.
  3. The lead fast-forwards `~/claude_tools/gmd` and runs `scripts/lane-gmd-sync.sh`. In the
     same step the lead merges the branch that carries the re-vendored files and the new pin, so
     master's pin moves with upstream.
  4. Every branch in flight merges master. Until it does, its A7 fails with `upstream moved
     <file> after the pin <sha>: re-pin on master, then merge master`. The message tells the
     builder the failure is not their defect.

  No agent writes to `~/claude_tools/gmd` (L342; green-311's brief).
- **Upstream commits expected in 0.94.0**, in this order:
  1. 35.0's slices (A, then B with the lock, then C);
  2. D7 (settled by L556);
  3. 35.4's `--json` on `attr get|set`.

  35.3 and 6b's groups are in flight meanwhile, and each takes a re-pin by merging master.
  {#d6-order}
- **Recorded.** SPEC §1 states the home and the mirror. No ADR is needed: SPEC is GMD's normative
  document, and the check enforces the home. {#d6-body}

## Slices and files {#files}

There is one RED and one GREEN. GREEN builds in the order A, B, C; each slice's RED rows are
named below. **Why this order:** B's `attr set` and `edge set` and C's views read A's node and
edge attributes, and C's `view render` writes through B's write contract and lock.
{#files-order}

- **A, the format core** (35.3 needs it): D1, D2, D2b, D2c, D6, and `gmd attr get` and
  `gmd edge get` (the first part of the new `section.py`).
  - Upstream, then mirrored: `lint.py` (with the commit check and the strict `record_kinds`
    reader), `gmd`, `SPEC.md` (§1 home, §2 versions, §3 `anchor-on-attr`, new §3a attributes and
    the intrinsic rule, new §3b record kinds, §4 the commit form, §5 edge attributes: their
    grammar, identity and the `row` convention, §11 an indexer extracts node and edge
    attributes, §14), `PRIMER.md`.
  - **Upstream only, not mirrored:** `scripts/test-lint-gates.py`, upstream's own gate test.
    - RED writes its new cases, one for each new lint code, in a littlebig clone of the
      upstream repo.
    - GREEN never changes them, and runs the script in its upstream clone before it reports.
    - The lead runs it before the fast-forward (D6 step 2).
    - No lane runs it.
  - Refmatrix: `src/refmatrix/ingest_gmd.py` (`parse_gmd` node attributes and
    `GmdNode.rel_attrs`, meta key order, commit refs), `src/refmatrix/instructions.py` (one
    regex, `PRACTICE_EDGE_RE`, bug-652), `scripts/check-gmd-parity.py` (with
    `[edge-attrs-unread]`), new `scripts/check-attr-rebuild.py` (D2c), new
    `scripts/gmd-rewrite-colon-edge-attrs.py` and the 24 docs it rewrites, new
    `tools/gmd/UPSTREAM`, new `scripts/check-gmd-vendor.py`, `tools/gmd/audit.py`.
- **B, sections** (35.4 needs it): D3, D4. In `section.py`: `section get|set`, `attr set`,
  `edge set|rm` and the write lock, plus SPEC's new §6a extent and §6b write contract.
- **C, views** (35.3 needs it): D5, in `lint.py` and `section.py` (`view render`, `view show`),
  edge columns and edge conditions, `@edges` in `view_records`, plus SPEC's new §10a.
- **Tests:**
  - a new `tests/test_gmd_attributes_sections_views.py`;
  - attribute-parity and edge-parity rows added to `tests/test_gmd_anchor_parity.py`;
  - D7's rows in `tests/test_gmd_lint_requires_version.py`;
  - A15's case in `tests/test_instruction_units.py` `test_practice_amendments`;
  - `tests/test_gmd_zero_warnings.py`: RED adds `unknown-gmd-version`'s and
    `commit-unchecked`'s must-fail fixtures to `WARN_FIXTURES`. That file's `test_every_warn_class_has_a_must_fail_fixture` reads every
    literal `"warn"` issue in `lint.py`, and GREEN may not change tests.
- **Not changed:** `store.py`, `daemon.py`, `verbs.py`, `cli/` and the hooks. `scripts/lint-gmd.sh`
  gains D7's step (35.3 adds `--view`). 35.0 leaves its gate-file list unchanged; 35.3 adds
  `section.py` to it. {#files-body}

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
  `section.py --json` instead of building D3 and D4 again. It passes `--lock-wait` to D4's lock.
  {#downstream-body}

**What L569 changes for 35.3** ([[task-35.3-records-and-views]]; arch-353 decides each mapping,
the verbs and the migration). {#downstream-l569-353}

- **The record (35.3 D1).** "Every cell is an attribute, verbatim" holds only for intrinsic
  cells. A relational cell becomes `rel:` lines in the record's attribute block, its
  qualifiers as edge attributes. My reading of today's columns, for arch-353 to settle:

  | family | intrinsic (node attributes) | relational (edges) |
  |---|---|---|
  | queue | `order`, `item`, `state` | `release` (`ships-in -> [[pop/releases/<v>]] {items=…}`), `refs` (bugs, specs; rulings as `[[ledger-rulings#rulings]] {row=L…}`) |
  | plans | `order`, `status`, `what-remains` | `plan` (the plan doc), `where`, `evidence` |
  | standalone | `order`, `status`, `what-it-is` | `task` (the spec it links), `where`, `evidence` |
  | releases | `order`, `state`, `theme` | `holds` (the rows and bugs it holds), `fixed-by` (`[[commit:<sha>]]`) |
  | findings | `order`, `severity`, `question`, `finding`, `consequence`, `outcome`, `opened`, `closed` | `report` (`reported-in -> [[bsd-…]]`), `prior` with `reach` and `class` as its attributes, `owner`, `evidence` (a fix commit, `[[commit:<sha>]]`, or a ruling row) |

  {#downstream-l569-table}
- **A gain from the graph:** a finding with no `prior` edge is `novel` with reach `n/a` by
  construction. The contradiction `bsd-tally.py` checks today (`novel` exactly when `prior` is
  `none`) cannot be written.
- **Mixed cells.** A cell such as `bug-584, bug-586 in 0.93.0; bug-585, 34.1 and G25 in 0.94.0`
  is split into one edge per target, with what qualifies it as an attribute. A cell the
  migration cannot split is refused and named, never guessed. 35.3 states the splitter.
- **Verbs and schemas.** 35.3 names its verbs and adds them to `.gmd/config.yml`
  `extra_verbs`, since an undeclared verb fails refmatrix's strict gate. It declares each of its
  record kinds in `record_kinds` ([[#d2-edges-schema]]): five node types, one per family (Q9 =
  a), so 35.3 D1 splits `pop-row` into the queue, plans and standalone families' own types.
- **Commits.** A fix sha becomes a `[[commit:<sha>]]` target of at least 8 hex characters. The
  migration refuses a shorter sha and names it, and a sha git lacks fails lint as
  `dangling-commit` ([[#d2-edges-commit]]).
- **Views (35.3 D2).** Relational columns become edge columns (`rel:<verb>`, D5) under today's
  labels, so `head=` is unchanged. Their cell text changes, from today's prose to rendered
  targets and attributes. So 35.3's migration check (the view equals the table it replaces)
  holds byte for byte only for intrinsic columns, and compares relational columns as sets of
  targets.
- **Readers (35.3 D4).**
  - `checks.builtin_open_findings` reads `id` and `level`, both intrinsic, and is unchanged.
  - `bsd-tally.py` reads `prior`, `reach` and `class` from `view_records`' `@edges`, not from
    a rendered cell.
  - `pop-drift.py` finds a sha as a commit target through `@edges`.
- **The one-row edit (35.3 D3).** An intrinsic field is `gmd attr set`, and a relation is
  `gmd edge set|rm`. For example, closing a finding is `attr set … outcome=upheld
  closed=<date>` plus an edge for its evidence.
- **L570.** The migration writes records to files only. The store follows by sync, and once the
  records are synced the rebuild check covers them ([[#d2-source]]). {#downstream-l569-353-body}

**What L569 changes for 35.4** ([[task-35.4-section-verb]]). {#downstream-l569-354}

- The verb gains three actions over the toolkit's edge commands (D4): `edge_get`, `edge_set`
  and `edge_rm`, each through `--json`. That means three parity seeds and their CLI twins.
- The replace result's `graph` gains `rels.changed`: an edge whose attributes changed is
  reported, not refused.
- The `drop_edges` form `#<owner> rel: <verb> -> <target>` is unchanged, because attributes are
  not part of an edge's identity.
- `edge_set`'s target may be a commit (`[[commit:<sha>]]`), passed through as written. A
  commit git lacks is refused through D4 step 5 as `dangling-commit`, and a verb or key outside
  the record kind's schema as `schema-edge` or `schema-attr`.
- 36.8 (the store) reads `GmdNode.rel_attrs` into `link_attrs` and widens
  `check-attr-rebuild.py` to edge attributes ([[#d2-source]]). 35.0's bridge already creates the
  commit nodes (L575).
  {#downstream-l569-354-body}

**Settled at RED (red-350 A1, A2, 2026-12-08).** A14 runs on a real test daemon with a forced
snapshot; tracked rows come from `rmx sync -f <file> --semantic`, and `ingest-gmd` leaves files
untracked (outside D2c's default scope). C6 has no "file changes between the read and the write"
case: `view render` runs the same step 7 re-read as `section set` (one implementation, B5 tests
it), and D4's lockless window stays named, not closed; D4 is unchanged. `view_records(path)`
returns a list in document order of `{"params": {...}, "records": [...]}`, one per view.
{#red-settled}

## RED tests {#red}

These run through the toolkit's CLI (`python3 tools/gmd/lint.py`, `tools/gmd/gmd …`), through
`scripts/lint-gmd.sh` on a `tests/gmd_gate_tree.py` checkout, and through `rmx ingest-gmd` on a
`rmx_sandbox.short_root` store. No live store is touched. The fixture docs are `gmd: "0.2"`
unless a row says otherwise.

| # | slice | test | asserts | E at HEAD |
|---|---|---|---|---|
| A1 | A | `test_attribute_block_is_read_on_an_anchored_heading` [block only, inline only, both, a `rel:` inside the block, a value with a link and inline code] | `gmd attr get f#x` prints the merged pairs in D2's order (inline, then block); `gmd attr get f#x state` prints the bare value; an absent KEY exits 1 naming it; lint passes, and the value's link resolves; a line with a trailing space is an attribute; an inline `alias=[a, b]` gives aliases and no `reserved-attr` | `gmd: unknown subcommand 'attr'` |
| A2 | A | `test_attribute_errors_are_named` [run-on line, duplicate key, reserved `line`, inline conflict, unanchored heading, `{#y}` on an attribute line] | lint exit 1, each code named; no anchor `y` registered | lint exit 0 |
| A3 | A | `test_a_0_1_doc_reads_no_attribute_block` [A1's block-only and inline-only bodies at `"0.1"`, plus a view marker] | the block is not read (`attr get` prints nothing for it, lint 0 errors); the inline pair is read as today; the marker gives `needs-0.2` | `unknown subcommand 'attr'` |
| A4 | A | `test_unknown_gmd_version_warns` [`"0.3"`, `"2"`; `"0.1"` and `"0.2"` stay clean] | warning `unknown-gmd-version`; `--strict` exits 1. RED also adds the class's fixture to `tests/test_gmd_zero_warnings.py` `WARN_FIXTURES` | `--strict` exit 0 |
| A5 | A | `test_store_meta_carries_attributes_under_its_own_keys` [A1's block-with-`rel:` body; an inline `line=99`] | after `rmx ingest-gmd`, the `doc#x` meta holds `state` and `next`; the `rel:` inside the block is an edge from `doc#x`; meta `line` stays the heading's line under `line=99` | `KeyError: 'state'` |
| A6 | A | `test_parity_gate_compares_attributes` (in `test_gmd_anchor_parity.py`) | the gate exits 0 and its output counts the attribute sets compared | the output has no attribute count |
| A7 | A | `test_mirror_matches_its_pin` [the real `tools/gmd`; a planted byte change in an exact file; an edit to a localized file; an unlisted tracked file; a planted upstream move of a mirrored file; a pinned sha the upstream lacks; no upstream repo] | real: exit 0; each planted mismatch: exit 1, naming the file; the last two: exit 2, naming the cause | `can't open file …check-gmd-vendor.py` |
| A8 | A | `test_toolkit_runs_on_the_system_python` [`/usr/bin/python3` (3.9.6 here): lint on a 0.2 doc, `section get`, `attr get`, `attr set --dry-run`, `view render --dry-run`] | each output and exit equals the run under the dev interpreter | `unknown subcommand 'attr'` |
| A9 | A | `test_where_an_attribute_block_starts` [a `{#root}` heading, then `rel:` lines, then prose with no blank line; a one-line first paragraph `note: see below`; a two-line paragraph starting `note: see`; a block, then a `rel:` line, then a key; the A1 body under an unanchored heading] | the first: no attributes and lint clean; the second: attribute `note`; the third: `attr-block-run-on`; the fourth: both keys, and the edge on the heading; the fifth: `attr-no-anchor` | `unknown subcommand 'attr'` |
| A10 | A | `test_edge_attributes_are_read_and_checked` [one target with `{items="bug-585, 34.1" since=2026-12-07}`; two targets sharing `{k=v}`; a `[a, b]` value; the colon form `{ruling: "L130"}`; a key twice; one `(owner, verb, target)` on two lines; `weight=high`; the same lines in a 0.1 doc] | `gmd edge get f#x` prints the owned lines; `parse_gmd`'s `rel_attrs` holds each line's attributes, the two-target line's for both targets; in 0.2: `bad-edge-attrs`, `duplicate-edge-attr`, `duplicate-edge`, `bad-edge-weight`, each named; in 0.1: none of these codes, lint as at base | `gmd: unknown subcommand 'edge'` |
| A11 | A | `test_parity_gate_compares_edge_attributes` (in `test_gmd_anchor_parity.py`) | the gate exits 0 on A10's 0.2 fixture and its summary counts `edges: <n> attribute sets compared` | the output has no edge count |
| A12 | A | `test_commit_targets_resolve_in_git` [a real repo under a short `mkdtemp()` root with one commit: its 8-hex prefix as a `rel:` target, its full sha in a body line; a 7-hex prefix; upper-case hex; `[[commit:<sha>#x]]`; a blob's sha; a sha the repo lacks; the doc copied outside any checkout; the 8-hex line in a 0.1 doc; `rmx ingest-gmd` of the first doc and of the copy outside any checkout] | lint clean on the first; `bad-commit-ref` for the 7-hex, upper-case and anchored forms; `dangling-commit` for the blob and the missing sha, naming each; outside a checkout the `commit-unchecked` warning, and `--strict` exits 1; the 0.1 doc gives `dangling-doc` as at base; after the ingest no pending ref names `commit:`, and both refs link to the one concept `commit/<full sha>` (the 8-hex prefix as its alias); the doc ingested outside any checkout links to `commit/<written form>` and prints `commit refs unresolved: 1` | lint exit 1, `dangling-doc` on `[[commit:…]]` |
| A13 | A | `test_record_schema_is_enforced_per_kind` [`.gmd/config.yml` declaring `pop-row` with `attrs: [order, state]` and `edges: [ships-in]`; a 0.2 `pop-row` record carrying `release: 0.94.0`, `rel: refs -> …` and `{#x note=y}` on a heading; the same record at 0.1; a 0.2 doc of an undeclared node type with the same lines; config faults: a kind without `edges:`, a block list `- order` under `attrs:`, a kind twice, an unknown verb in `edges`, an `edge_facets` entry for an unknown verb; a valid `edge_facets` entry, `ships-in: [items]`, beside the kind] | `schema-attr` naming `release` and `note`, `schema-edge` naming `refs`, exit 1; the 0.1 and the undeclared docs: neither code; the valid facet changes nothing; each config fault: `bad-config` naming `.gmd/config.yml:<line>`, exit 1 | no `schema-attr` or `schema-edge` in lint's output |
| A14 | A | `test_a_rebuild_from_the_files_reproduces_the_store` [a 0.2 corpus ingested with `rmx ingest-gmd` into a short-root store; then, each followed by `rmx ingest-gmd`, an attribute changed, one removed, a record deleted and an anchor renamed (each edit's nodes are rewritten in a later run than the untouched files' nodes, and the rebuild is later still); then `scripts/check-attr-rebuild.py --store`; then that store's doc-level stamps cleared (`clear_tracked_stamps`); then a key written into one node's meta in that store only; a file edited after its last ingest; a scope with no GMD file] | after the edits: exit 0, and the summary counts the nodes compared (nodes written in different runs compare equal: no time- or run-dependent key); after the stamps are cleared: still exit 0 (doc-level bookkeeping is not compared); the store-only key: exit 1, a `[rebuild-parity]` line naming the node and the key as `store-only`; the edited file: skipped, counted and printed, not compared; the empty scope: `compared none`, exit 1 | `can't open file …check-attr-rebuild.py` |
| A15 | A | `test_practice_amendments` (extended, `tests/test_instruction_units.py`; bug-652) [a new case: the project's unit carries `rel: amends -> [[practice-fixture-amend#<unit>]] {row=L1}`] | served exactly as the plain `amends` case is: the amended text, and no `rel:` line left in the served text | the packaged text is served and the `rel:` line stays in it (the edge is not read) |
| A16 | A | `test_no_rel_line_carries_an_unread_attribute_tail` (in `test_gmd_anchor_parity.py`) [fixture 0.1 docs with `{ruling: "L130"}`, `{bug: "bug-112", gate: "fixed and reachable from master"}`, `{rows: "L312, L313"}` and `{row=L130}`; two lines `{bug: "bug-186"}` and `{bug: "bug-221"}` on one owner, verb and target; two such lines whose `note` differs; the rewrite script on copies of all of these; the real repo scope through the parity script] | the colon lines: exit 1, one `[edge-attrs-unread]` line each, naming file and line; `{row=L130}` is clean; the rewritten copies read `row=L130` and `row=bug-112 gate="fixed and reachable from master"` and `{rows: "L312, L313"}` reads `row="L312, L313"`, one attribute; all pass; the first pair becomes one line `{row="bug-186, bug-221"}`; the pair whose `note` differs is left and named; the real scope has no `[edge-attrs-unread]` line | no `[edge-attrs-unread]` check: the colon lines pass, and the real scope's 40 lines go unnamed |
| B1 | B | `test_section_get_returns_the_extent` [heading with a subsection and trailing blanks; a fenced `## Fake`; paragraph; list item with continuation and nested item; table row] | stdout is the file's bytes over D3's extent; `sha == sha256(text)`; the stderr line | `unknown subcommand 'section'` |
| B2 | B | `test_section_set_splices_only_the_section` [a plain file at mode 0640; a symlinked doc] | `--apply --base`: bytes outside the span identical; the section equals the content; mode 0640 kept; inode changed; no candidate left; a `get` returns the new `sha`; the symlink is still a link and its target holds the change | as B1 |
| B3 | B | `test_section_set_refuses_an_unnamed_graph_drop` [drop `#sub`, drop a `rel:`, move a `rel:` under another anchored heading, an unclosed fence, rename the target, a sibling heading inside; a `rel:` moved past a paragraph anchor under one heading; `--drop-anchor sub` on a replace that keeps `#sub`; the unclosed fence with every anchor it swallows named by `--drop-anchor` (the `6b6a610` shape)] | refused, file unchanged; the first three apply once named; the paragraph-anchor move applies unnamed (same owner, D4 step 4); naming the kept `#sub` is refused, naming it; the fence is refused even with its anchors named (the fence gate, not the graph diff, refuses it) | as B1 |
| B4 | B | `test_section_set_refuses_a_new_lint_finding` [new `[[#nolocal]]`, a new cross-doc `[[bdoc#nosuch]]` (`dangling-anchor`), malformed `rel:`, a stale view inside; then two findings already in the doc, planted below the span: an `unknown-verb` warning and an old stale view, with a replace that changes the span's line count] | each new one refused naming its code, including the cross-doc `dangling-anchor` (only `dangling-doc` is unjudged); a new `[[nosuch]]` applies, listed as unjudged; the replace over the planted findings applies, because they were already there, though both moved lines and the stale view's message names the path (line numbers and paths masked, D4 step 5) | as B1 |
| B5 | B | `test_section_set_needs_the_current_base` [none, stale (edited after the dry run), a 12-hex prefix; content equal to the section with a stale base and with none] | none and stale refused (stale names the current sha), file unchanged; the prefix applies; equal content gives `changed: false` either way, with bytes, inode and mtime unchanged | as B1 |
| B6 | B | `test_attr_set_rewrites_only_the_block` [change, add, `--unset`, create a block on a bare heading, create one on a heading followed by a `rel:`-only run, `--unset` of the last key, a value with `\|`, `--dry-run`; refused: a newline value, `--unset` of an absent key, a reserved key, a key in the inline list, a 0.1 doc, a paragraph anchor; exit 2: a bad key shape, `KEY=`] | only those lines change, and a new block sits between blank lines; the `rel:` run stays separate below the new block; the last `--unset` leaves the section as it was before the block; `--dry-run` writes nothing; each refusal is exit 1 naming its reason, file unchanged; the exit-2 cases name the key | `unknown subcommand 'attr'` |
| B7 | B | `test_every_real_pop_section_round_trips` (real input: copies of `workflow/plan-of-plans.md` and `workflow/bug_registry.md`) | for every anchored heading, `get` then `set` of the same text gives `changed: false`; the extents nest by level | as B1 |
| B8 | B | `test_section_get_refuses_what_it_cannot_address` [not GMD, `f#` (empty anchor), an unknown anchor near `one`, an anchor in a fence, `_h1`, an anchor carried twice, a CR in the file, a `\x0c` and a U+2028 in the file, non-UTF-8; exit 2: a missing file, a ref with no `#`] | each is refused with D3's named reason (the empty anchor lists the top-level anchors, the unknown one suggests `one`, the twice-carried one names both lines) | `unknown subcommand 'section'` |
| B9 | B | `test_section_get_is_bounded_by_max_bytes` [default on a 20 KB section, 100, 0, -1] | whole lines within the budget, `truncated`, the whole section's `bytes` and `sha`; stderr names the cut and the children; 0 reads it whole; -1 is exit 2 | as B8 |
| B10 | B | `test_section_set_dry_run_writes_nothing` | the JSON holds `diff`, `base`, `graph` and `lint`; the file's bytes, inode and mtime are unchanged; no candidate is left beside it | as B8 |
| B11 | B | `test_writes_take_the_directory_lock` [a helper process holds the `flock` on the doc's directory (a gate, not a sleep); `section set --apply`, `attr set` and `view render` with `--lock-wait 0.2`; `section get` and a dry run while it is held; two `attr set` processes on different sections of one file, released together] | the three writes are refused with `another GMD write holds <dir> (waited 0.2 s)`, file unchanged; the read and the dry run succeed; both concurrent writes land | as B8 |
| B12 | B | `test_edge_set_and_rm_write_one_line` [add to a record with a block; add to a heading with a `rel:` run and no block; add to a bare heading; change one attribute; `--unset` one; a value with spaces (quoted); `rm`; refused: a value with `"`, an edge on a two-target line, a 0.1 doc, a paragraph anchor; exit 2: a target that is not `[[…]]` or a URL] | only that line is added, rewritten or removed, in the place D4 names; `rm` drops exactly that edge and nothing else is refused; each refusal is exit 1 naming its reason, file unchanged | `unknown subcommand 'edge'` |
| B13 | B | `test_a_changed_edge_attribute_is_reported_not_refused` [`section set` that changes one edge's attributes; one that also drops an edge] | the first applies, with `graph.rels.changed` listing old and new attributes; the second is refused until the drop is named | as B1 |
| C1 | C | `test_view_render_writes_the_record_table` [`@ref`/`@anchor`/`@title`, `head`, `where`, natural and `-` sort, `7a` against `a7` and `B2` against `b10`, a missing value under `sort=k` and `sort=-k`, `\|`] | exact region bytes; `7a` before `a7`, `B2` before `b10`; the missing value last both ways; a second render is a no-op | `unknown subcommand 'view'` |
| C2 | C | `test_lint_reports_view_faults` [record edited after the render, a hand edit inside the region, unclosed, unknown param, `head` and `cols` lengths differ, missing source, source outside the repo, a source through a symlink that leaves the repo, a source with no record, two views in one section, a view under an unanchored heading, a view before the first heading] | each code from D5; exit 1 | lint exit 0 |
| C3 | C | `test_a_view_of_the_open_findings_reads_as_the_table` (real input: today's OPEN.md rows as 0.2 records) | the rendered region with `head=` equal to the current header gives the same `(id, level)` pairs through `checks._table_rows` as the current file | `unknown subcommand 'view'` |
| C7 | C | `test_view_show_prints_the_rendered_doc` [a stale view and a fresh one; a `view-bad-param` view; a 0.1 doc with a marker; a doc with no view; through `gmd view show`] | stdout is the doc with the stale region rendered; the file's bytes and mtime are unchanged; the bad view keeps its region, with a stderr line and exit 1; the 0.1 doc prints unchanged with `needs-0.2`, exit 1; no view: unchanged, exit 0 (the `lint-gmd.sh --view` alias is 35.3's test) | `unknown subcommand 'view'` |
| C8 | C | `test_view_render_refuses_what_it_cannot_render` [one doc with a fresh view, a stale view and a `view-bad-param` view; a 0.1 doc with a marker; a doc whose source is missing] | the stale view is written; each refusal is a named line; exit 1; the other views and docs are still rendered | `unknown subcommand 'view'` |
| C9 | C | `test_view_renders_edge_columns` [`rel:ships-in` with zero, one and two edges, with and without attributes; `rel:ships-in.items`; `where=rel:ships-in`, `where=!rel:ships-in`, `where=rel:ships-in=pop/releases/0.94.0`; `sort=rel:ships-in`; `view_records` on the same doc] | exact cells (`[[pop/releases/0.94.0]] (items=bug-585, 34.1)`, joined by `, ` in document order; empty for none); the conditions select as named; the sort is `view-bad-param`; each record's `@edges` lists verb, target, attributes and line | `unknown subcommand 'view'` |

{#red-table}

## Guards and mutants {#mutants}

- **G1 `test_0_1_corpus_reads_unchanged`.** Over the real scope of `scripts/lint-gmd.sh`, plus a
  planted 0.1 doc that has an attribute-shaped block after an anchored heading:
  - no 0.1 node has a block attribute: its attributes equal its inline list, as before;
  - no 0.1 doc gets a code from D2 or D5;
  - the planted doc's lint output equals the 0.1 linter's output. The 0.1 linter is `git show
    a541248:lint.py` in the upstream repo, which is the linter refmatrix mirrors at `267acc78`.
    It is a constant in the test because a lane slot is a clone at a sha, with no `master` to
    name a base.

  G1 passes at HEAD. It exists to kill mutant 1.
- **Why A7 and G1 stay.** Process-v2 (L386, item 2) cut process-only tests to those that guard
  the live store and the generated config. 2c57b794 then removed the repo-scope GMD gate tests
  and the vendoring checks. A7 and G1 are of that kind, but both guard the live store, the class
  process-v2 kept.
  - **A7** guards the linter that runs on every memory write. The memory hook and save-state
    run the upstream copy, while the gate runs the mirror, and `audit.py` drifted with nothing to
    see it. A7 is also the only enforcement of Q275's home.
  - **G1** guards the graph the store ingests from every 0.1 doc. A parser change that moved one
    0.1 attribute or edge would change the live store's nodes: the bug-036 and bug-179 class.
  - **D7's L1-L6** run on fixture repos and test a new gate behaviour. That is the "linter
    behaviour on fixtures" class 2c57b794 kept.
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

  Added after the L552 review:

  27. a write that takes no lock (B11);
  28. the lint comparison leaves the path unmasked (B4, the old stale view);
  29. a `rel:`-only run is read as a block (A9);
  30. natural sort compares an int with a str (C1);
  31. `view render` skips a view it cannot render, silently (C8);
  32. naming a kept item is accepted (B3);
  33. the unclosed fence passes once its swallowed anchors are named (B3);
  34. the `dangling-doc` exception widened to `dangling-anchor` (B4);
  35. findings compared with line numbers unmasked (B4, the planted warning).

  Added with L569 (edge attributes):

  36. a two-target line's attributes given to its first target only (A10);
  37. `duplicate-edge` keyed without the owner (A10);
  38. edge-attribute checks run in 0.1 docs (A10, G1);
  39. parity compares edges without their attributes (A11);
  40. `edge set` rewrites a line other than the edge's (B12);
  41. a changed edge attribute counted as a dropped edge (B13);
  42. an edge column rendered in sort order, not document order (C9).

  Added with A2, A3 and L570:

  43. a 7-hex commit ref accepted (A12);
  44. a blob's sha accepted, with no `^{commit}` peel (A12);
  45. git absent or failing read as resolved, not `commit-unchecked` (A12);
  46. the commit form read in a 0.1 doc (A12, G1);
  47. a commit ref recorded as a pending doc ref (A12);
  48. `schema-attr` skips inline attributes (A13);
  49. an unparseable `record_kinds` line read as no schema (A13);
  50. the schema applied to a 0.1 doc or an undeclared kind (A13);
  51. the rebuild check compares only the keys the rebuild has, so a store-only key passes (A14);
  52. a stale file compared, or skipped uncounted (A14);
  53. `compared none` exits 0 (A14);
  54. `PRACTICE_EDGE_RE` still ends at `]]` (A15);
  55. the rewrite changes a value, drops a key, renames a key outside the row set, or splits a
      list value into several attributes (A16);
  56. the `[edge-attrs-unread]` check skips 0.1 docs (A16);
  57. two prefixes of one commit make two nodes (A12);
  58. an unresolvable commit ref linked uncounted (A12);
  59. two row lines on one identity left as two edges, or a pair with differing attributes merged
      (A16);
  60. `edge_facets` read leniently, so a facet for an unknown verb passes (A13);
  61. the check compares doc-level entities, so cleared stamps report differences (A14).
- **Untested, by design.** No test covers step 5's refusal of a lint that times out, exits 2 or
  prints no summary. It would need a fake `lint.py`, and `section.py` imports the real one. The
  lead reads that path in the merge review.
- **Live check.** In its clone, GREEN:
  - runs `gmd section get workflow/plan-of-plans.md#queue-notes`;
  - on a scratch 0.2 copy, turns two POP rows into records and runs `attr set` and then
    `view render`;
  - reports the bytes each call read against the whole POP's size at its sha;
  - reports the time `section set` takes on the POP;
  - runs `check-attr-rebuild.py` on a copy of the dev tree's store and reports its time and its
    summary line. {#mutants-body}

## Risks {#risks}

1. **Prose in a doc bumped to 0.2 can read as attributes.** The bump is deliberate (D1). Only
   the run right after an anchored heading is read, a `rel:`-only run is not a block, and
   `attr-block-run-on` names a half-match. A one-line first paragraph in the attribute shape does
   become an attribute (A9), so the task that bumps a doc (35.3 bumps the POP, `OPEN.md`,
   `CLOSED.md` and `releases.md`) lists every attribute the bump creates, using `gmd attr get` on
   each anchored heading, and checks the list before committing.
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
9. **A lock on a directory serializes every toolkit write in it.** The bookkeeping dirs hold many
   records, so writes to different records wait for each other. Each write holds the lock for
   two lint runs (0.76 s each on the POP, measured by 35.4), and the wait is bounded at 10 s.
10. **The upstream fast-forward puts a new linter live before refmatrix merges it.** The lead
    reads the diff and runs upstream's gate test first (D6 step 2).
11. **A relation written as a node attribute renders empty** in its view's edge column. The
    kind's schema reports it as `schema-attr` for every declared kind ([[#d2-edges-schema]]).
    In a doc of an undeclared kind nothing does, so a new record kind declares its schema when
    it is introduced.
12. **Splitting mixed cells into edges can lose wording.** 35.3's splitter refuses a cell it
    cannot split, naming it, and the qualifiers it can split become edge attributes, not
    dropped text.
13. **Edge cells are longer than today's prose** (targets render as `[[…]]` with their
    attributes), so a whole view costs more to read. Plan-35's saving comes from reading and
    editing one record, which edges do not change; 35.3 may show `rel:<verb>.<key>` where the
    targets are not needed.
14. **Until 36.8, the store drops edge attributes.** Queries on them wait for 36.8. The files,
    the views and `view_records` read them from the source meanwhile, so nothing in 35.0 or 35.3
    depends on the store having them.
15. **A commit that only an unfetched clone holds is `dangling-commit`** in the tree that records
    it. If the lead records GREEN's head in the dev tree before fetching the branch, lint and
    `edge set`'s step 5 refuse. Fetching the branch is the merge read's first step, so the lead
    fetches before recording, and the error names the sha and the repository. D7's fetch covers
    the commits master holds.
16. **The rebuild check runs only where a store is.** Between releases a store-only attribute
    would go unseen until the release run. Every writer writes files (D2c), so the release run
    checks the bridge; it is not the only barrier.
17. **Other `rel:` readers.** A census of the `rel:` readers outside the two parsers found one
    that an attributed edge breaks. `instructions.PRACTICE_EDGE_RE` ends at `]]`, so an
    attributed `amends` or `supersedes` edge of an instruction unit is silently not read, and
    its line stays in the served text. SPEC §5 always allowed the tail, so this is a defect
    today, bug-652; 35.0 widens the regex (A15). The others read only a target
    prefix or skip `rel:` lines: `memory_index._REL_TARGET_RE`, `practices._REL_LINE`, the
    line skips in `memory_index` and `recall_pack`, `scan._COMPOSITE_TARGET`, and `slice.py`,
    which already reads the tail.
18. **Readers that take every `[[…]]` as a doc** see a commit ref as a doc named
    `commit:<sha>`. `telemetry._WIKILINK_RE` harvests it as a name that matches no item, so it
    never fires; `slice.py` lists it as a link. Neither changes.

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
- **Q9 (answered (a) by the lead).** Which node types does 35.3 declare schemas for? A3
  says four kinds, while 35.3 D1 names three node types (`pop-row`, `release`, `bsd-finding`).
  **(a, rec, taken)** one per family whose allowed sets differ, so the queue, plans and
  standalone families each get a node type (five in all); (b) the three, with `pop-row` allowing
  the union of the three families' keys, so a queue row may carry `what-remains` unflagged.
- **Q10 (answered (a) by the lead).** Where does the rebuild check run on the live store?
  **(a, rec, taken)** as a step of the release-deploy skill's live check, on a copy of the dev
  tree's store after the deploy's sync; (b) there and at each plan's completion.
- **Q11 (answered (a) by L575).** Who creates the commit node? **(a, rec, taken)** 35.0's
  bridge, as arch-360 proposed, so commit edges are in the graph from 35.0's deploy; (b) 36.8,
  with 35.0's bridge counting what it skips (L574 (1) as first written).
- **Q12 (answered (a) by L575).** Should the colon rewrite rename the row keys? **(a, rec,
  taken)** rename `ruling`, `bug`, `bugs` and `rows` to `row`, so a query for a row finds every
  edge that cites it; the target still names the table; (b) keep them as written (L574 (5) as
  first written). {#questions-list}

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
   least one refusal. Each write holds D4's lock ([[#d4-lock]]). This is what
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

**Settled (L556).** The user answered this section's three questions (a) each: Q319 (the merge
result), Q320 (the fetch into the private ref) and Q321 (a conflict falls back). RED writes
L1-L6 and GREEN builds D7 as written below. {#d7-settled}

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
     of the two sides (Q319 = a, L556).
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
     (conflict)`. The verdict is the working tree's (Q321 = a, L556).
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
   - **Otherwise the gate fetches** (Q320 = a, L556): `git fetch --quiet --no-tags <target repo>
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
     there is already unjudged.
   - **Writes in check-only mode.** 35.3 D6's check-only gate writes no tracked or working-tree
     file, and D7 keeps to that. Its step writes inside `.git` only: the objects that
     `merge-tree` and the fetch create, and the one private ref `refs/gmd-lint/target`. That is
     the whole of what check-only allows. {#d7-decision-list}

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

1. **Time (L555).** The commit check already overruns its time limit (bug-631). On the merge
   of `8985f393` in this clone, the PostToolUse dispatcher stopped gmd-lint "by the dispatcher's
   time budget after 3.2s": that is the elapsed time when it was stopped, not a budget constant
   (the dispatcher's budget is 9 s). D7's fetch and `merge-tree` add to that path.
   - A time limit never drops a function or a step, and raising the limit alone is no fix.
   - perf-cc's review of today's commit check (bug-631, read-only) covers the whole path first:
     its correctness, its duplicated work and its slow legs, every leg and not only D7's. It
     runs before D7 builds.
   - GREEN times the gate in a clone with and without D7's step, and reports both numbers next
     to perf-cc's findings, with each leg's share.
   - Only after that review does the budget itself go to the user. {#d7-risk-time}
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

### Questions, answered (L556) {#d7-questions}

- **Q319 (D7's first question): (a).** Lint resolves against the merge result of REF into
  HEAD. A link to a doc either side deleted, or to an anchor master removed, still fails.
- **Q320 (D7's second): (a).** The gate fetches the dev tree's master into the private ref
  `refs/gmd-lint/target`, from local origins only, within 10 s, and moves no branch or
  `origin/*` ref.
- **Q321 (D7's third): (a).** A merge conflict in a GMD path falls back to today's resolution, with
  one line naming the paths. {#d7-questions-list}
