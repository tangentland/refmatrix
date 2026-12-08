---
gmd: "0.1"
id: refmatrix/gmd-spec
title: "GMD v0.2 — Graph Markdown Conformance Spec"
tags: [gmd, spec, reference]
metadata:
  node_type: spec
---

# GMD v0.2 — Graph Markdown Conformance Spec {#root}

**Graph Markdown.** A markdown-compatible convention for documents that carry typed relations and stable addressability. Designed to replace plain Markdown in Claude projects (CLAUDE.md, SKILL.md, memory files, notes) while remaining readable in any Markdown viewer.

Status: draft v0.2 (v0.1 2026-05-16; v0.2 2026-12-08)

## 1. File {#file}

- Extension: `.gmd` (preferred) or `.md` when filename is hardcoded by tooling (e.g. `CLAUDE.md`, `SKILL.md`, `MEMORY.md`).
- Encoding: UTF-8, LF line endings.
- MIME type (proposed): `text/markdown+graph`.
- A conforming document is valid CommonMark with the optional extensions defined below.
- Any non-GMD-aware reader MUST be able to render the file as Markdown without error.
- A document is recognized as GMD by the presence of `gmd:` in its frontmatter, regardless of file extension.
- **Home.** The canonical home of this spec, its primer, the reference toolkit (`lint.py`,
  `slice.py`, `audit.py`, `migrate_memory.py`, `section.py`, `init.py`, `gmd`) and its gate test
  (`scripts/test-lint-gates.py`) is the `gmd` repository (`~/claude_tools/gmd`). A project that
  vendors the toolkit keeps a pinned mirror: a manifest names the upstream sha and each mirrored
  file, exact or localized, and a check fails when the mirror and its pin differ. A change lands
  upstream first, then the mirror is re-pinned.

## 2. Frontmatter {#frontmatter}

YAML frontmatter is optional. When present, it occupies the first block of the file, delimited by `---` lines.

Reserved keys:

| Key | Type | Meaning |
|-----|------|---------|
| `gmd` | string | Schema version, `"0.1"` or `"0.2"`. Presence signals GMD-awareness. |
| `id` | string | Document-level stable ID. Globally unique within a project. May contain `/` to express namespace hierarchy. |
| `title` | string | Human title. Falls back to first H1. |
| `tags` | list | Free-form labels. |
| `imports` | list | Other GMD docs whose IDs may be referenced unprefixed. |

All other keys are user-defined and preserved verbatim.

`id` and `title` are strings. A non-empty list for either (`id: [a, b]`, or `id:` followed by
`- a` items) is an error (`bad-frontmatter-type`), and an ingester refuses the file rather than
guessing which element is meant; a legacy `name:` read as the id follows the same rule. An empty
value (`id:`, `id: []`, `title:`) is absent: the fallback id (the filename stem) and title apply.

### Versions {#versions}

- `gmd: "0.2"` declares 0.2. A `"0.1"` doc keeps its exact 0.1 meaning: a 0.2 toolkit reports
  the same issues for it and an indexer reads the same nodes, edges, references and attributes.
- Attribute blocks (§3a), commit references (§4) and views (§10a) are read in 0.2 docs only.
  The inline attribute list (§3) and edge attributes (§5) are 0.1 syntax, read in every doc.
- A view marker in a 0.1 doc is an error, `needs-0.2`; it would otherwise be a comment nothing
  checks.
- The section tooling (§6a, §6b) adds no syntax and works on both versions.
- Any other `gmd:` value is a warning, `unknown-gmd-version`, and the doc is read as 0.1, so a
  mistyped 0.2 doc would lose its attributes: a strict gate fails on the warning.
- `metadata.node_type` names a doc's record kind (§3b).

### Project namespace {#project-namespace}

`id` is unique *within a project*, so the project is what makes an id globally
addressable. Any doc that may be read alongside another project's corpus — an agent
definition, a shared template, a memory file — SHOULD carry a project-prefixed id:

```yaml
id: cliquedb/gmd-curator        # not: gmd-curator
```

The prefix is the project name, resolved in this order:

1. `project:` in `.gmd/config.yml` at the repo root.
2. Otherwise the repo directory name (nearest ancestor holding `.git`).
3. Paths under `~/.claude/` are the reserved namespace `claude` — the global agent,
   command and memory trees are shared, not project-scoped.

Within its own project a doc MAY still be referenced unprefixed: `[[other-doc#anchor]]`
resolves against `<project>/other-doc` as well as the literal id. So adding a prefix to
an existing id does not break links that already address it bare.

A reference that resolves only by matching a *filename stem* shared by several docs is
ambiguous; implementations SHOULD warn and authors SHOULD use the prefixed id.

### Declaring a file (and opting out) {#declare}

A file is GMD only if its frontmatter carries `gmd:`. An implementation MUST treat a
missing `gmd:` key as an ERROR rather than a warning, because an undeclared file is
not parsed as GMD at all: none of its anchors, wikilinks or `rel:` edges are checked,
so a doc can drift out of the graph while the linter reports success. A warning there
is a gate that cannot fail.

A genuinely flat file — a one-line-per-entry index, a generated list — opts out IN THE
FILE, on line 1, with a reason:

```markdown
<!-- not-gmd: flat one-line-per-entry index, regenerated by the memory writer -->
```

The reason is required: an exemption without one moves the decision out of the file and
into whoever reads the linter. An implementation MAY additionally exempt a specific
generated filename by name (`MEMORY.md` in the reference implementation), where the
generator cannot be taught to emit the marker.

### Unclosed code fences {#fences}

An implementation MUST report an unclosed code fence as an ERROR. A parser toggles an
`in_code` flag on each fence, so a stray opening fence makes every heading, anchor and
`rel:` edge below it parse as code and silently stop existing. This is not a formatting
nit — it DELETES nodes from the graph, and a linter that only reports malformed
constructs cannot report absent ones.

## 3. Block IDs {#block-ids}

Any block-level element MAY carry a stable ID using the CommonMark attribute-list syntax:

```
## Section title {#section-id}

A paragraph with an ID. {#para-1}

- list item with id {#item-a}
```

Rules:

- ID syntax: `{#` followed by `[a-z0-9][a-z0-9._/-]*` followed by `}`.
- IDs MAY contain `/` to express hierarchy (e.g. `project/foo`,
  `reference/bar`). Convention: slash mirrors filesystem subdirectory layout
  or namespace grouping. IDs MUST NOT start or end with `/`, and MUST NOT
  contain consecutive `//`.
- IDs MUST be unique within the document.
- A block carries at most one ID; more than one `{#id}` on a line is an error.
- IDs MUST be stable across edits to surrounding content. Renames are breaking changes.
- IDs MAY appear at end of heading, paragraph, list item, blockquote, code fence info string, or table row.
- Attribute lists MAY carry additional key/value pairs: `{#s1 kind=store status=draft}`.
- Attribute values containing whitespace MUST be quoted: `{#s1 title="my store"}`.

A reader that does not understand `{#id}` MUST render the attribute list as plain text or hide it; either is conforming.

The inline list is read with one grammar, `([a-zA-Z_][\w-]*)=("[^"]*"|\[[^\]]*\]|\S+)`, quotes
stripped; values are strings. `alias=[a, b]` declares the node's aliases, not an attribute. In a
0.2 doc an inline key that is a store or syntax word (`id`, `rel`, `aliases`, `doc`, `anchor`,
`level`, `line`, `gmd_node`) is `reserved-attr`.

## 3a. Node attributes {#attributes}

A record's fields are node attributes. In a 0.2 doc an **attribute block** follows an anchored
heading:

```markdown
## Row 6c: the fix round {#6c}

state: GREEN running
next: the lead's merge read
rel: ships-in -> [[pop/releases/0.94.0]] {items="bug-585, 34.1"}

Prose, if any, after a blank line.
```

- **Attribute line:** `^([a-z][a-z0-9_-]*): [ \t]*(\S.*?)[ \t]*$` at column 0, any key but
  `rel`. The value is the rest of the line, trimmed, never empty, one line, a string.
- **The block.** A candidate run starts at the first non-blank line after an anchored heading
  and runs while each line is an attribute line or a `rel:` line; a blank line, a heading, a
  fence or EOF ends it. A run with at least one attribute line is the block; a line of any other
  shape before the run's end is `attr-block-run-on`. A run of `rel:` lines only is not a block.
  A one-line first paragraph in the attribute shape is an attribute.
- **Owner.** The block belongs to the anchored heading it follows; a `rel:` line in it stays an
  edge of that heading. A block under an unanchored heading is `attr-no-anchor`. Paragraph and
  list-item nodes keep the inline list.
- **Order.** A node's attributes are its inline pairs in written order, then its block pairs.
- **A `[[...]]` in a value** is a mention, resolved like any body link.
- **Intrinsic only.** A field that names another node (a doc, a section, a record, a release, an
  agent, a ledger row, a commit) is a relation: write it as an edge (§5), its qualifiers as edge
  attributes. Node attributes describe the node itself (state, next step, order, a date).
- **Errors (0.2 docs):** `duplicate-attr` (a key twice in one block), `attr-conflict` (a key in
  the block and the heading's inline list), `reserved-attr` (`id`, `rel`, `alias`, `aliases`,
  `doc`, `anchor`, `level`, `line`, `gmd_node` in a block), `anchor-on-attr` (a `{#...}` on an
  attribute line: like a `rel:` line it is not a block, and no anchor registers there).

An indexer stores a node's attributes under their own keys and writes its structural keys after
them, so an attribute never overwrites one.

## 3b. Record kinds {#record-kinds}

`.gmd/config.yml` may declare, per `metadata.node_type`, the node-attribute keys and edge verbs a
record of that kind may carry, and the edge attribute keys an indexer facets:

```yaml
record_kinds:
  pop-row:
    attrs: [order, item, state]
    edges: [ships-in, refs, derives-from, depends-on]
edge_facets:
  ships-in: [items]
```

- In a 0.2 doc of a declared kind, a node attribute outside `attrs` (block or inline) is
  `schema-attr` and a `rel:` verb outside `edges` is `schema-edge`. A 0.1 doc, a doc with no node
  type and an undeclared kind are not checked; a mention is not checked. The schema says what is
  allowed, not what is required.
- Both blocks are read strictly: a kind line at two spaces, exactly one `attrs: [...]` and one
  `edges: [...]` flow list at four spaces; a facet line `  <verb>: [keys]`. Any other line, a
  kind missing a list, a kind or facet verb declared twice, or a verb neither recommended nor in
  `extra_verbs` is `bad-config`, naming `.gmd/config.yml:<line>`. Read leniently, a broken
  schema would silently become none.

## 4. References {#references}

Four reference forms, in order of preference:

1. **Local**: `[[#section-id]]` — same document.
2. **Cross-document**: `[[doc-id#section-id]]` — `doc-id` matches another doc's frontmatter `id` or filename stem.
3. **External**: standard Markdown link `[text](url)` for non-GMD targets.
4. **Commit** (0.2 docs): `[[commit:<sha>]]`, 8 to 64 lower-case hex characters and no anchor.
   A commit is a node, so a sha is an edge target or a mention, never an attribute value. A
   linter resolves it in the doc's git repository, existence only, with one batch-check per
   repository: `dangling-commit` when git answers missing or ambiguous (a blob's sha is
   missing: it is peeled to a commit), `bad-commit-ref` for a malformed form, and the warning
   `commit-unchecked` when the doc is outside a checkout or git cannot answer. In a 0.1 doc the
   form is a reference to a doc named `commit:<sha>`. An indexer links it to the node
   `commit/<full sha>`, with the written prefix as its alias.

`[[...]]` syntax is permitted at any inline position. Renderers without wikilink support render it as literal text; this is conforming.

## 5. Typed edges {#typed-edges}

Typed relations are declared with `rel:` lines. A `rel:` line is a single line at any block position that matches:

```
rel: <verb> -> <target> [{attrs}]
```

- `<verb>` is a kebab-case identifier. Recommended vocabulary in §8.
- `<target>` is a reference (`[[#id]]`, `[[doc#id]]`, or URL).
- `{attrs}` is an optional attribute list (`{weight=0.8 confidence=high}`), read with §3's
  grammar in every doc: string values, quotes stripped, one line. A tail that does not parse
  whole (the colon form `{k: "v"}` included) carries no attributes.
- **Identity.** An edge is `(owner, verb, target)`, the owner being the nearest anchored heading
  above the line, else the document root. Attributes are not part of identity: a changed
  attribute is not a dropped edge. Several targets on one line are one edge each, with the same
  attributes.
- **Table rows.** A table row without its own anchor is targeted through its table's anchor and
  a `row` attribute; several rows of one table on one owner are one edge with one comma-separated
  `row` value (`{row="L312, L313"}`).
- **`weight`** is the one key with a meaning: an explicit weight for that edge only.
- **Errors (0.2 docs):** `bad-edge-attrs` (the braces do not parse whole), `duplicate-edge-attr`
  (a key twice on one edge), `duplicate-edge` (one identity on two lines), `bad-edge-weight` (a
  `weight` that is not a decimal number).
- A `rel:` line attaches the edge to its nearest enclosing block with an ID. If no enclosing block has an ID, the edge attaches to the document root.
- Multiple `rel:` lines MAY appear consecutively. Order is not significant.
- A `rel:` line MUST start at column 0 and occupy the entire line.
- A `rel:` line carries no block ID; `{#…}` there is not an anchor.

Conforming Markdown renderers display `rel:` lines as plain text. GMD-aware tools extract them into the graph index.

Example:

```
## Persistent memory layer {#s1}

Append-only log of facts referenced by ID.

rel: solves -> [[#p1]]
rel: depends-on -> [[#s1.1]]
rel: supersedes -> [[old-design#stateless]] {confidence=high}
```

## 6. Hierarchy {#hierarchy}

The document tree is defined by CommonMark heading nesting. Non-heading blocks belong to the nearest preceding heading.

A node's address is the chain of IDs from document root, joined by `/`:

```
project-alpha/p1/p1.1
```

This is derived, not authored. Authors reference by leaf ID only.

## 7. Graph {#graph}

The graph layer is the union of:

- Implicit parent/child edges from heading hierarchy (verb: `parent`).
- Explicit `rel:` edges.
- Implicit `mentions` edges from any `[[...]]` reference that does not appear inside a `rel:` line.

Edge directionality is from source (the enclosing block) to target.

## 8. Recommended verb vocabulary {#verb-vocabulary}

Open set — any kebab-case identifier is legal. The following verbs SHOULD be used where applicable for interoperability:

| Verb | Meaning |
|------|---------|
| `supports` | source provides evidence for target |
| `contradicts` | source conflicts with target |
| `derives-from` | source is computed/inferred from target |
| `supersedes` | source replaces target (target is stale) |
| `amends` | source refines target — keeps target valid but narrows / adds exceptions |
| `depends-on` | source requires target |
| `instance-of` | source is an instance of target type |
| `part-of` | source is a component of target |
| `mentions` | weak reference, no semantic claim |
| `defines` | source is the definition of target term |
| `example-of` | source illustrates target |

Tools MAY warn on unrecognized verbs but MUST NOT reject the document.

## 9. Memory and skills profile {#memory-skills-profile}

When a GMD document is used as a Claude memory file or skill:

- Document frontmatter `id` is REQUIRED.
- Each top-level concept SHOULD have a stable `{#id}`.
- Cross-memory links SHOULD use `[[memory-id#node-id]]` rather than slug-based wikilinks.
- A `supersedes` edge marks a memory as replacing an older one. Loaders MAY filter superseded nodes from retrieval results.

## 10. Index (non-normative) {#index}

GMD-aware tooling MAY generate a sidecar index for retrieval acceleration. The index is derived and regenerable. Recommended location: `<file>.gmd.db` (DuckDB) alongside the document, gitignored.

Schema sketch:

```sql
CREATE TABLE nodes (
  doc TEXT, id TEXT, path TEXT, title TEXT,
  kind TEXT, attrs JSON, content TEXT, content_hash TEXT,
  PRIMARY KEY (doc, id)
);
CREATE TABLE edges (
  src_doc TEXT, src_id TEXT,
  verb TEXT,
  dst_doc TEXT, dst_id TEXT,
  attrs JSON, weight REAL
);
CREATE TABLE embeddings (
  doc TEXT, id TEXT, model TEXT, vec FLOAT[]
);
```

Index format is not part of conformance. Any tool may use any format.

## 11. Conformance levels {#conformance-levels}

| Level | Requirement |
|-------|-------------|
| **Reader** | Renders document as Markdown without error. Ignores `{#id}`, `[[...]]`, `rel:` lines, or shows them as plain text. |
| **Resolver** | Reader behavior plus: resolves `[[...]]` references to anchors when targets exist. |
| **Indexer** | Resolver behavior plus: extracts `rel:` edges, node attributes, edge attributes and the node tree; produces a queryable graph. |
| **Retriever** | Indexer behavior plus: returns subtree/ego-graph slices on demand, optionally ranked by vector similarity. |

A document is conforming if it parses as CommonMark and respects §3, §4, §5 syntax.

## 12. Reserved syntax {#reserved-syntax}

Future versions may assign meaning to: `@id`, `^id`, `(())`, `==text==`, lines beginning with `:` or `>>`. Authors SHOULD NOT use these forms.

## 13. Example {#example}

```markdown
---
gmd: "0.1"
id: project-alpha
title: Project Alpha
tags: [planning, draft]
---

# Problem {#p1}

Users lose context across sessions.

rel: motivates -> [[#s1]]
rel: observed-in -> [[incident-2026-03-12#root-cause]]

## Symptom {#p1.1}

Repeated questions about the same file.

rel: evidence-for -> [[#p1]]

# Solution {#s1}

Persistent memory layer keyed by stable IDs.

rel: depends-on -> [[#s1.1]]
rel: supersedes -> [[old-design#stateless]] {confidence=high}

## Append-only store {#s1.1 kind=store}

Facts written once, referenced by ID, never mutated in place.
```

## 14. Open questions {#open-questions}

Answered by v0.2: record fields (§3a node attributes, §5 edge attributes, §3b record kinds) and
generated index tables (§10a views). Open:

- Inline `rel:` shorthand for high-density authoring?
- Namespaces for cross-project doc IDs.
- Whether `parent` edge should be explicit or remain implicit-only.
- Conflict resolution when two docs claim the same `id`.
- Index file format standardization (DuckDB chosen here, others possible).
