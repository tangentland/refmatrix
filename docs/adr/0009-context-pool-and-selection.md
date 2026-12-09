---
gmd: "0.1"
id: refmatrix/adr-0009-context-pool-and-selection
title: "ADR-0009: One pool of context items in the graph, related by attributed edges, curated at write time and selected by event, who, mode and scope through one select step"
tags: [adr, context, memory, lessons, injection, selection, curation, modes, code-areas, graph, edge-attributes, plan-36]
metadata:
  status: Accepted
  created: 2026-12-07
---

# ADR-0009: The context pool, its curator and its selection {#root}

**Status:** Accepted (the user, 2026-12-07, L576, Q337; written by ch-architect arch-360 as
Proposed, reviewed whole by the lead, L557) · **Date:** 2026-12-07 · **Implementation:** plan 36, tasks 36.1 to 36.8 ·
**Amendment** [[#amend-scope]] (typed scopes and their fingerprints, L581, L582, L584, L585): Accepted (the user, 2026-12-07, L589) ·
**Amendment** [[#amend-split]] (the agent-start lesson block is the split block, L616, L617, L619): Accepted (the lead, 2026-12-08, at 36.5's spec approval)

Every piece of context an agent may need (a feedback rule, an impression lesson, a spec lesson,
a registry lesson, a class fix, a ruling, a unit, a fact) is one **item**: an entity of the
store with a few intrinsic fields, related to the rest of the graph by **attributed edges**
(its scope, its sightings, its guard, what it supersedes). The file is the source; the store's
copies are derived and rebuildable from file content alone. One **curator** keeps the pool at
write time, writing files: it classifies, matches by mechanism through the graph, folds,
promotes by one ladder, retires, and holds a budget per scope. One **select** step serves every
push channel: `select(event, who, mode, cue)` takes the union of bitmap algebra over the pool's
concept cells (the cue's **code areas**) and a graph walk from the cue's modules and symbols,
read from the store's lock-free read snapshot with no daemon call, and ranks it by **relevance
to the cue**, the context's **mode** reordering kinds and strength breaking ties. It drops what
the context already holds and packs the rest under the channel's budget, most relevant first. One once-ledger and one delivery row record it. This ADR sits beside ADR
0007, keeps its principle, and amends eight of its sections ([[#amends]]).

rel: part-of -> [[refmatrix/adr-0000-adr-overview]]
rel: implements -> [[plan-36-context-exposure#tasks]]
rel: derives-from -> [[plan-36-context-exposure#design]]
rel: derives-from -> [[plan-36-context-exposure#modes]]
rel: derives-from -> [[plan36-replay-2026-12-07#for-the-spec-list]]
rel: derives-from -> [[context-exposure-inventory-2026-12-07#candidates]]
rel: derives-from -> [[ledger-rulings#rulings]]
rel: derives-from -> [[agent-brief-arch-360#amendments]]
rel: depends-on -> [[refmatrix/adr-0007-instruction-architecture#principle]]
rel: depends-on -> [[refmatrix/adr-0007-instruction-architecture#not-memory]]
rel: depends-on -> [[refmatrix/adr-0007-instruction-architecture#removal-order]]
rel: amends -> [[refmatrix/adr-0007-instruction-architecture#contract]]
rel: amends -> [[refmatrix/adr-0007-instruction-architecture#dispatcher]]
rel: amends -> [[refmatrix/adr-0007-instruction-architecture#once]]
rel: amends -> [[refmatrix/adr-0007-instruction-architecture#cap]]
rel: amends -> [[refmatrix/adr-0007-instruction-architecture#ledger-row]]
rel: amends -> [[refmatrix/adr-0007-instruction-architecture#pointers]]
rel: amends -> [[refmatrix/adr-0007-instruction-architecture#memory-index]]
rel: amends -> [[refmatrix/adr-0007-instruction-architecture#context-review-report]]
rel: amends -> [[refmatrix/adr-0005-memory-dir-layout#hooks]]
rel: depends-on -> [[refmatrix/adr-0006-module-layout-and-layering#family]]
rel: depends-on -> [[refmatrix/adr-0008-two-tier-verb-host#lanes]]
rel: depends-on -> [[plan-34-negation#g3-split]]
rel: depends-on -> [[plan-34-negation#g6]]
rel: depends-on -> [[plan-34-negation#g7]]
rel: depends-on -> [[task-10.3-plan-10-injection-dedup#decisions]]
rel: related-to -> [[task-35.0-gmd-0-2#d2-attributes]]
rel: amends -> [[task-agent-start-context#d2]]
rel: related-to -> [[exploration-impression-routes#lessons]]
rel: related-to -> [[exploration-registry-prior#forward]]
rel: related-to -> [[agent-brief-m8-registry-prior#rubric]]
rel: specifies -> [[task-36.1-code-areas]]

## Context {#context}

The user, 2026-12-07 (L557): "we need a unified mechanism/pattern for exposing memories,
feedback, impressions, etc at the right time, intelligently scoped content selected from the
pool of applicable context, and with the ongoing content managed at write time". Then: L561
(recall is intersected with the mode of operation, read from STM); L565 (Q325 to Q330: one
scope vocabulary of named code areas defined by globs; the curator run by the lead through one
verb; one promotion ladder; prompt text no selection cue; I1.g re-specced as the first slice);
L566 (plan approved); L568 ("graph has suffered because we're not leveraging it": the solution
rides the store's primitives); L569 ("we should have attached the attributes to the edges");
L570 (every attribute in the file and in the store, the file the source, so a rebuild from file
content alone reproduces the store); L571 (prompt recall and scan-prompt are channels under
select, the prompt text only their knowledge query); L572 (three facets: area, the registry's
Family as the mechanism facet, the SA question). {#context-ask}

What ctx-inv's inventory measured at `7d8a59c7`
([[context-exposure-inventory-2026-12-07#headline]]): {#context-measured}

- About 20 delivery mechanisms over 7 pools, with 4 packers, 6 ledgers, 5 scope taxonomies and
  caps in 6 units. Nothing selects across kinds.
- Every measured delivery miss is on a subagent row (M8: 26 of 26 salience plus retrieval
  misses), and nothing is pushed to a subagent by relevance.
- Salience misses outnumber retrieval misses (12 to 2 on ch-bsd rows); check-gap is the largest
  class after novel.
- Push keyed on prompt text is little used (scan-prompt 8 of 113 credited; pushed memories
  touched 5 of 3,686; 48% of delivered items already held). Tool-keyed units work, with
  once-per-context and a ledger.
- The content that would have stopped a subagent's defect is scoped by what the subagent is
  about to change; only the brief uses that key, by the lead's hand
  ([[context-exposure-inventory-2026-12-07#divergence-scope]]).

Measured for this ADR (arch-360, 2026-12-07, at `d29131ff`): {#context-arch360}

- **The daemon cannot be on the push path.** Both of this agent's orient-first
  `mcp__rmx__memory_recall` calls answered `VerbBusyError ... the daemon is busy` (after 25 s and
  12.5 s); ctx-inv's two did the same that morning
  ([[context-exposure-inventory-2026-12-07#m-self]]): 4 of 4 in two agent contexts. The same
  agent's `rmx-master memory get` answered from the read replica ("the daemon is busy; reading
  the replica"). The replica is the store, without the daemon. These ran on 0.93.0: bug-626
  (`a68fe477`, in 0.93.1) has since moved the `memory_recall` op off the writer lock, so that one
  cause is gone. The decision does not rest on it but on the class: a daemon op can still be busy
  or down, queue behind a lane, or fall back to the writer with no wait bound (bug-633); a
  read of the replica in the calling process has none of these.
- **A brief's named files discriminate.** Over the 263 briefs in `workflow/agents/`, with the 6
  files named by at least 20% of briefs set aside, a brief names a median of 2 code areas besides
  `process` (mean 1.9, max 7; 34 name none) ([[task-36.1-code-areas#evidence]]).
- **Every tracked file can be placed.** A 13-area table of globs places all 5,005 tracked files,
  with no file tied between two areas.
- **The bridge drops edge attributes today.** `ingest_gmd._REL_RE` captures a `rel:` line's
  `{...}` and `current.rels` keeps only `(line, verb, target)`; `entity_links` has one `weight`.

What exists and is reused, not rebuilt: {#context-reuse}

- The store's primitives (`PROJECT_PROFILE` `#primitives`): entities, concepts, linkage cells
  `(linkage, concept) → bitmap of entity ids`, `linkage_types.inverse_of`, `linkage_evidence`,
  the facts log, the lock-free read replica (`catalog.read.duckdb`) every CLI read uses, the
  PageRank table and local-push PPR (`ppr.py`) already run on it by scan-prompt.
- The bridge (`ingest_gmd`): GMD anchors become concept nodes `<doc-id>#<anchor>`, `rel:` lines
  become links; `supersede.memory_edges` is the one reading of `supersedes`, `amends` and
  `encoded-as`.
- `memory_index.CLASS_MAPS` (one kind-keyed table, one reader) and its class lines.
- `hook_budget` (the one budget table, `fit_blocks`, `clip_utf8`) and the pointer-line form.
- 10.3's `stm/<session>.emitted/` with its per-context marker, and I1.b3's once entries in it.
- The instruction ledger (`instructions.LEDGER_KEYS`) on `jsonl_ledger`.
- Plan-34's history (G5), fold (G6), supersede with its trajectory line (G7) and contradiction
  resolution (G3), built in plan-34's slices.
- STM's tool events, each with `tool`, `refs` and `origin` (`stm_capture.tool_event_fields`).
- The brief readers (`agent_ledger._BRIEF_RE`, `agent_limits.brief_path_of`).
- The registry's `Family`, `Prior` and `Guard` columns (L272) and M9's lesson map.
- GMD 0.2's node attributes (task 35.0, arch-350), for intrinsic fields of an anchored item.

## Decision {#decision}

### 1. The pool: items, intrinsic fields and attributed edges {#pool}

An **item** is an entity of the store: a memory row, or the concept node of a GMD doc or anchor
(`<doc-id>` or `<doc-id>#<anchor>`: an impression ledger bullet, a spec lesson, a PATTERN file),
or a registry row or L-row, which 36.2 makes nodes (ids `bug-NNN`, `LNNN`). An item keeps **only
intrinsic fields**; everything it relates to is an **attributed edge** (L569). Strength and
status are **derived from the edges**, never stored as fields. {#pool-lead}

**Intrinsic fields:** {#pool-fields}

| field | values | rule |
|---|---|---|
| `kind` | `feedback`, `impression`, `spec-lesson`, `registry`, `class-fix`, `ruling`, `unit`, `fact` | derived from the home (the memory type and folder, the file, the table); written only where the home does not say it |
| `form` | `rule`, `lesson`, `procedure`, `fact` | defaults by kind (feedback and ruling: `rule`; impression, spec-lesson, registry, class-fix: `lesson`; unit: by its kind; fact: `fact`); written to override |
| `gist` | one line of at most 160 B UTF-8, "a change that does X → do Y" | required for forms `rule` and `lesson` |
| `question` | `SA-1` ... `SA-10`, or `other:<label>` | the self-audit facet: the check that would catch it |
| `family` | the registry's ten Family values | the mechanism facet (L572; M8: siblings share a mechanism, not a file); a registry row's own column, optional elsewhere |

{#pool-fields-table}

The amendment [[#amend-scope-typed]] (Accepted, L589) moves `question` and `family` into `mechanism:`
typed scopes.

**Edges** (`rel: <verb> -> [[target]] {k=v ...}`, attributes per GMD SPEC §5, the syntax agreed
with 35.0 ([[#open]] 1)): {#pool-edges}

| verb | target | attributes | derives |
|---|---|---|---|
| `scoped-to` | an area node (`[[code-areas#<area>]]`), a role (an agent definition's node), a mode node (`[[#mode-building]]` and its siblings) | none | the item's scope; no `scoped-to` area: general. Scope is set by hand: a cross-cutting lesson gets no area, never the areas of the paths its example happens to name (rep-365 lost four priors that way, [[#select-replay]]) |
| `sighted-in` | the finding, registry row, report, `spec issues:` line or L-row that saw it | `date`, `severity` (`BULLSHIT`, `GATE`, `SKETCHY`, `MEH`, `bug`, `spec-issue`, `ask`); 35.3's name for the value, not A2's `level`, so one value has one facet name (L574) | strength = the number of distinct sightings |
| `guarded-by` | the test that guards one site (target form in [[#open]] 1) | none | `guard`: a test; no `guarded-by` and no `encoded-as`: `prose-only` |
| `encoded-as` | the unit (deny, check, inject, skill) that now carries the rule | none | status `encoded`: the item leaves the lesson step for the unit's binding |
| `supersedes`, `amends` | another item | plan-34 G7's (`date`, a short `why`) | status `superseded` (the target); an amendment folds (G6) |

{#pool-edges-table}

**Status, derived:** `history` (the file moved to plan-34's history), `retracted` (plan-34 G2's
mark), `superseded` (an inbound `supersedes` whose action ran), `pending` (one whose action has
not run, plan-34 G7), `encoded` (an outbound `encoded-as`), else `live`. Select delivers `live`
items, and a `pending` pair only as plan-34 G3 and G7 say. {#pool-status}

**Where it is written** (L570: the file is the source; Q326 as amended by L569): {#pool-homes}

| kind | home | intrinsic fields | edges |
|---|---|---|---|
| `feedback`, `fact` (memories) | memory dir file | frontmatter `pool:` (`gist`, and `form` or `question` when set) | `rel:` lines under `#root` |
| `impression` | memory dir: a standalone file, or a bullet `{#imp-*}` in a ledger memory | the file's frontmatter `pool:`; a bullet's GMD 0.2 node attributes (35.0) | `rel:` lines under the file's root or the bullet's anchor |
| `spec-lesson` | `workflow/spec-lessons.md`, one anchored bullet each | the bullet's node attributes | `rel:` lines under the bullet |
| `class-fix` | the PATTERN file in `workflow/bullshit/` | frontmatter `pool:` | `rel:` lines under `#root` |
| `registry` | a row of `workflow/bug_registry.md` | the row's columns: `Family` → `family`; one new column, `Lesson` → `gist` (`-` when the row teaches nothing past its fix) | the row's columns read as edges: `File(s)` → `scoped-to` its files' areas; `Seen` → sightings; `Guard` → `guarded-by` or `encoded-as`; `Status` → status |
| `ruling` | an L-row of `workflow/ledgers/rulings.md` | its bold lead sentence → `gist` | the repo paths its cells name → `scoped-to` their areas; "supersedes Lnnn" in a later row → `supersedes` |
| `unit` | `src/refmatrix/templates/**`, `.claude/{triggers,checks,skills,rules}` | its `unit:` block; optional `pool:` for `gist`, `question` | `rel:` lines; `bind` gives events and who |

- **One parser** reads every home (36.2) and the **bridge derives the store's copies**: an item's
  fields as concept cells (`kind:<k>`, `form:<f>`, `question:<q>`, `family:<f>`), its edges as
  links with their attributes ([[#edge-attrs]]). A registry row's and an L-row's columns are read
  as the same fields and edges, so one query selects across kinds (L568).
- **A rebuild from the files reproduces the store's pool** (L570): the one rebuild-parity script
  compares them ([[#edge-attrs]], 35.0's node half widened by 36.8).
- **An invalid item is a named, counted finding.** It is not pushed and is still pulled by name
  and by recall. An item with no fields is knowledge only (recall, pull) until 36.2's backfill.
- **Nothing delivered today loses its delivery:** today's views (`MEMORY.md`, the class maps,
  `IMPRESSIONS.md`, `spec-lessons.md`, the `spec-lessons` skill) keep rendering what they render
  until 36.6 moves always-on text ([[refmatrix/adr-0007-instruction-architecture#removal-order]]).
- **A view groups by a field or an edge and holds no taxonomy of its own.**

### 2. Edge attributes in the store {#edge-attrs}

Built by 36.8, before 36.2 (L569). The file is the source; this is the derived copy. {#edge-attrs-lead}

- **The bridge keeps a `rel:` line's attributes.** The syntax is agreed with 35.0 (its D2b and
  `#d2-edges-agreed`, arch-350, 2026-12-07) and the open points are ruled by L574 as amended by
  L575: SPEC §5's trailing `{...}` read with SPEC §3's attribute-list grammar
  (`parse_gmd`'s `_ATTR_LIST_RE`), values strings with no YAML typing, a key twice on one edge an
  error. `parse_gmd` hands them over as `GmdNode.rel_attrs`, keyed by the rel line's number. A
  line with several targets gives each target the same attributes.
- **Edge identity is (owner, verb, target),** the owner being the nearest anchored node above
  the line; attributes are outside it, so changing one is not a drop. In 0.2 docs a second line
  with one identity is lint's `duplicate-edge`; in 0.1 docs the first line in document order
  wins and the collision is counted and printed.
- **A sparse sidecar table** `link_attrs(entity_id, linkage_id, concept_id, attrs)` (`attrs` a
  JSON object of strings; the primary key is the three ids), one row per edge that has
  attributes. It is written in the same transaction as the edge's `entity_links` row and deleted
  wherever that row is deleted: every deleter of `entity_links` is listed and changed together
  (the bridge's clear, purge, forget, the replica merge). `entity_links` is not altered (its
  upsert is the path of the DuckDB `ON CONFLICT` crashes in this project's memory). One table
  serves 35.0's relational record fields and plan 36's edges, built once by 36.8.
- **The edge rides every bridge path:** a pending ref (target not yet ingested) carries its
  attributes and they land with the edge, so ingest order cannot decide what a rebuild holds;
  the `{#root}` mirror onto the doc entity carries the same attributes.
- **No edge key is reserved; `weight` is the one with a meaning** (L574). An edge without it
  keeps the doc's authority weight
  (`_doc_authority`, as today); an explicit `weight=` (a decimal, lint's `bad-edge-weight`)
  overrides the authority for that edge only. The verbatim string is also kept in `link_attrs`,
  so `entity_links.weight` stays a derived column and rebuild parity compares it like any key.
- **A table row is a target's address.** A row with no anchor of its own is targeted by its
  table's anchor plus `row`: `[[ledger-rulings#rulings]] {row=L513}`. 35.0's one-time rewrite of
  the colon-form lines renames `ruling`, `bug`, `bugs` and `rows` to `row` (L574 (5) as amended
  by L575), so one key names a table row's target and 36.8 indexes every such edge. Several rows
  on one identity stay one edge whose `row` is one list attribute (`row="L312, L313"`), because
  the store's link key has room for one edge per (owner, verb, target); the rewrite merges
  same-identity pairs so the first-line rule drops no row. `row` is a facet: 36.8's facet writer
  writes one cell per listed row.
- **A commit is a node** (35.0: `[[commit:<sha>]]` in 0.2 docs): the namespaced concept
  `commit/<full sha>`, as `import/<m>` is. The bridge resolves the written prefix to the full sha
  with one `git cat-file --batch-check` per repo and records the written prefix as its alias (a
  variant concept linked `same_as`, the store's existing form), so two prefixes of one commit are
  one node. **35.0's bridge creates it** (L574 (1) as amended by L575), so commit edges are in the
  graph from 35.0's deploy. A ref it cannot resolve (outside git, or git answers `missing` or
  `ambiguous`) links to `commit/<written form>` and is counted and printed (`commit refs
  unresolved: <n>`), never a pending doc ref. A fix sha is an edge to this node, never an
  attribute. `link_attrs` stays 36.8's.
- **The facts log's link event carries `attrs`,** so log replay restores them, and a rebuild from
  the files reproduces them (L570). The read replica carries the table, as it carries every other.
- **Set algebra over attributes.** A verb's categorical keys are **facets**, declared in
  `.gmd/config.yml` `edge_facets:` (verb to keys, flow lists, read strictly; lint's `bad-config`
  for a facet of an undeclared verb), beside 35.0's `record_kinds:`. The bridge also writes the
  cell `<verb>.<key>` with concept `<value>` holding the edge's source, so
  `sighted-in.severity:BULLSHIT` is a bitmap like any other. Plan 36 declares `sighted-in:
  [severity]` and `row` on the verbs that cite table rows. Other keys (dates, a `why`) are read by
  SQL over `link_attrs` for filters and ranking.
- **Selecting by target.** A verb whose cells must select sources by target (`scoped-to`:
  "every item scoped to area X") is registered with its inverse linkage (`linkage_types.inverse_of`;
  `scoped-to`'s is `scope-of`, so the cell `scope-of:<area>` holds the items scoped to it), and
  the bridge writes both cells, as `calls` and `called_by` are written today.
- **The verbs are declared** in `.gmd/config.yml` `extra_verbs` (the repo gate fails an
  undeclared verb).
- **Rebuild parity (L570) is one script.** 35.0 builds `scripts/check-attr-rebuild.py --store
  <root>` for node attributes: it rebuilds a throwaway store from the files through the
  production bridge under a short `mkdtemp()` root, opens a copy of the store's read snapshot
  read-only, skips files edited since the last sync (counted), and exits 1 on `compared none`.
  36.8 widens it to `link_attrs`, keyed (owner name, verb, target name), printing `[rebuild-parity]
  <owner> <verb> <target>: rebuild {...} store {...}` and naming `store-only` and
  `rebuild-only`. It runs in the suite on temp stores and at a release on the live store's copy,
  never in `lint-gmd.sh` (a clone has no store). The facts-log replay is a second path to the same
  property; the rebuild from the files is the one L570 names.

### 3. The scope vocabulary: three facets {#scope}

**Named code areas, defined by globs** (Q325), are the one **place** vocabulary; the registry's
**Family** is the **mechanism** facet and the **SA question** the **check** facet (L572). Each is
a concept namespace in the graph (L568). The amendment [[#amend-scope]] (Accepted, L589) makes the three
facets types of one typed scope (`code:`, `mechanism:`) beside `process:`, `action:`,
`behavior:` and `other:`, from a closed topic list. {#scope-lead}

- **The area table** is project-local: `.claude/code-areas.md`, GMD, one `## <title>
  {#<area-id>}` section per area holding its globs. The mechanism (reader, matcher, lint, brief
  mapping, membership derive) is packaged; the table is the project's own. A project with no table
  has no areas: select makes no area cut there and says so once per session. {#scope-table}
- **An area is a concept whose membership its globs define** (A1): the anchor node
  `code-areas#<area>` is the concept; every doc and code entity whose path is a tracked file is
  linked to its area (`in-area`), derived at ingest and re-derived when the table changes (36.1
  D9). So an area is queryable like any concept (`in-area:code-areas#memory`), and the graph walks
  from an area to its files and back. {#scope-concept}
- **Every tracked file belongs to exactly one area.** The most specific glob wins (the longest
  literal text before its first wildcard); two areas tied on one file is a finding. A lint holds it
  at commit and over the whole tree (36.1). {#scope-one-area}
- **Shared files give a cue no area.** The table lists the files that most briefs name
  (measured: named by at least 20% of `workflow/agents/*.md`); they keep their area for the lint
  and the graph, but a cue that names them gains no area from them. This removes M9's R1 placebo
  at the source ([[exploration-impression-routes#part-b-list]]). {#scope-shared}
- **Area ids are stable addresses,** like anchors; a rename keeps the old id as an alias until
  nothing names it. {#scope-ids}
- **Family stays** (L572): its ten values, the column and the registry rule unchanged. The
  building mode's sibling rows and the curator's mechanism match read it. {#scope-family}
- **The SA question** is `SA-1` to `SA-10` or `other:<label>`, M9's Part A shape. {#scope-question}
- **What it replaces.** The 6 spec-lesson subjects become areas; the 12 feedback classes become
  areas and modes; the impression classes are the question facet. Two label sets stay because
  they are not scopes: ADR 0007's census ids (its claim ledger) and ADR 0002's compiled subjects
  (what a memory is about). The merge table is [[task-36.1-code-areas#merge]]. {#scope-replaces}

### 4. Modes of operation {#modes}

A mode says what kind of work a context is doing, so that select puts first the kinds of item
that work needs (L561). It is **read from STM and the event, never declared by the agent**, and
**it orders what is sent; it never excludes a kind and never hides a rule.** This refines
L561's intersection, by the user's answer (L576, Q338, [[#open-mode]]): read as a kind filter, the
mode lost 3 priors and gained 1 at 2 KB (architects lost their deferral impression, a builder a
project fact), so it reorders instead ([[plan36-replay-2026-12-07#mode]]). Enforcement and unit bindings ignore it. Each row is a node
an item can be `scoped-to`. {#modes-lead}

| mode | role signal | gate or skill signal | activity signal (the context's last tool events) | kinds it puts first, in order (every other kind follows) |
|---|---|---|---|---|
| `building` | `ch-builder` | `dispatch-red-green`, `mutation-loop` | edits under `src/` or `tests/` | `registry`, `impression`, `class-fix`, `feedback` {#mode-building} |
| `reviewing` | `ch-bsd`, `ch-code-reviewer`, `ch-security-auditor`, `ch-alignment` | `bsd-pass` | `git diff` or `git log` over a range; writes under `workflow/bullshit/` | `impression`, `class-fix`, `registry`, `ruling`, `feedback` {#mode-reviewing} |
| `specifying` | `ch-architect`, `ch-doc-writer`, `ch-work-summary` | `spec-lessons` | writes under `workflow/plans/` or `docs/adr/` | `spec-lesson`, `ruling`, `class-fix`, `registry`, `feedback` {#mode-specifying} |
| `orchestrating` | `main` (the lead) | `brief-gate` | `Agent`, `SendMessage`, merges, writes to the POP and the ledgers | `ruling`, `feedback`, `class-fix`, `spec-lesson` {#mode-orchestrating} |
| `releasing` | none | `release-version-gate`, `release-deploy-gate` | version edits, the deploy tree's pull, daemon or hub restarts | `feedback`, `class-fix`, `registry`, `ruling` {#mode-releasing} |
| `debugging` | `ch-runner`, `ch-performance-tuner` | none | a failing result in the last 3 (a non-zero exit, a traceback, `FAILED`, `Error:`); `rmx daemon` or log reads | `registry`, `feedback`, `impression` {#mode-debugging} |

{#modes-table}

**The detection contract** (36.4 builds it): {#modes-contract}

1. **Sources.** The envelope (`agent_type`, `agent_id`, the event); the context's once entries
   and ledger rows since its marker (the gates and skills it was given, `preloaded` rows); the
   context's STM tool events (`origin` = this context), the last K of them. Never prompt text.
2. **One source per signal.** A role's mode is declared in its agent core's frontmatter
   (`mode:`); a unit that signals a mode declares it in its `unit:` block (`signals:`). The
   lead is `orchestrating`. Only the activity rules are a table in code, with fixtures.
3. **Combination.** Each signal that fires names its candidate modes. All agree: that mode.
   They disagree: the union. None fires: no mode, the default order ("when in doubt, deliver
   again", ADR 0007 `#once`).
4. **Precedence orders.** The kinds the gate's mode puts first get the mode weight first, then
   the activity's, then the role's ([[#select-rank]]). No mode removes a candidate.
5. **Per item,** a `scoped-to` mode edge gives the item that mode's first weight whatever its
   kind.
6. **Shadow first.** Until 36.4's measure on recorded sessions, every mode weight is 1 (no
   reorder) and select records the mode it detected on its row, so the measure has data before
   any channel trusts it (plan-36 `#modes-build`).

### 5. `select(event, who, mode, cue)` {#select}

One engine function, called by every push channel; the four packers it replaces retire
(`recall_pack.pack`, scan's bundle packer, `instructions.pack`, I1.g's three-block builder).
Prompt recall and scan-prompt are channels under it (L571). {#select-lead}

- **Inputs.** `event`: the hook event (and the tool, for a tool event). `who`: session,
  `agent_id` or `main`, `agent_type`. `mode`: a mode set, or none, and the detector computes it.
  `cue`: the paths and symbols it names, the tool and an argument digest, the brief path, the item
  ids it names, and a knowledge query where the event has one.
- **Where it reads** {#select-source}: the store's **read replica**, opened read-only in the
  calling process, the path every CLI read already takes. It never dials the daemon, so a busy or
  down daemon costs it nothing ([[#context-arch360]]). A replica older than its bound is used and
  its age said on the row; no replica gives no lesson or graph step, a line in the payload and a
  cause on the row.
- **Scope is the union of two legs, at module grain** (rep-365, [[#select-replay]]):
  - **the glob leg, by set algebra:** `scope-of:<area>` for each cue area, union the general
    items (no area: the cross-cutting lessons, which so reach every brief);
  - **the graph leg:** a walk from the cue's **modules** and symbols (their entities; a module is
    a code file the cue names, or a module reference such as `daemon.OPS`, 36.1 D6) to the items
    that mention them, through PPR or a neighbour walk (`ppr.py`, the replica's PageRank),
    bounded by depth and count.

  Each leg reaches about a third of what the other misses. Then intersect `live`; a `lesson`
  needs at least the push threshold of sightings (2, Q328; a table value, so 36.5's replay can
  test 1); a `rule` is pushed at any strength. No mode removes a candidate.
- **Drop what the context holds** ([[#once-held]]).
- **Rank by relevance to the cue** {#select-rank}: the item's gist and Family (its mechanism)
  scored against the cue's text, the brief and the specs and plans it hops to, with the store's
  content ranker (`content_rank`); on an event with no text (a tool event) the graph leg's walk
  score is the relevance. The mode multiplies it by its kind weight (a table, 1 in shadow,
  [[#modes-contract]] 4). Ties break by strength, then `prose-only` before a test-guarded item,
  then the newest sighting (`sighted-in.date`). Strength is never the primary order: ranked by
  strength, either leg reaches no more than an SA-class index of the top lessons.
- **What it is measured against** {#select-replay}: rep-365's replay ([[plan36-replay-2026-12-07#for-the-spec-list]])
  is 36.5's acceptance harness (`replay.py`, `rows.tsv`), with a bar above its 11 of 46 missed
  priors at 2 KB. There, a scope-matched block ranked by strength reached 11; glob areas and the
  walk together reached 13; the median prior ranked about 120 to 134 of 600 to 1,150 candidates,
  so a better order, not a bigger block, is the lever.
- **Salience misses are not this block's to fix.** It reached 2 of 38: 16 had the prior in hand
  (their spec, an always-on rule or unit, a finding in the brief). Their lever is 36.3's ladder:
  a spec requirement promoted to an AC and a check, a rule to a unit ([[#ladder]]).
- **The pack, in order:** {#select-pack}
  1. **Enforcement,** as today: deny, ask or gate from the dispatcher. When it denies, asks or
     gates, its reason is the call's whole output and nothing below is marked delivered.
  2. **Unit injects** bound to the event (I1.b3's `context` units).
  3. **Lessons:** the gists of the selected `rule` and `lesson` items, each line labelled by
     kind and ending in its id.
  4. **Knowledge:** relevance recall where the event has a query, and in `building` and
     `debugging` the open and recurring registry rows of the cue's areas and Family as pointer
     lines.
  5. **One trailer** naming the ids it left out, then the one command that lists them (plan-34
     G11).
- **One ladder** under the channel's budget (`hook_budget`): knowledge becomes pointer lines
  first; lessons are then cut from the lowest rank into the trailer; units follow I1.b3's
  overflow rule; enforcement is never cut. A cut item writes a `dropped_bytes` row.
- **The cue per event** (Q329, L571): {#select-cue}

  | event | selection cue | knowledge query |
  |---|---|---|
  | `SubagentStart` | the brief, its named files and modules and those of the specs and plans it names (one hop, at the repo's current commit; the hub files give no area, 36.1 D6), captured at the parent's PreToolUse on `Agent` (I1.g D4's pairing); the role's mode | the brief text and its hop's |
  | PreToolUse / PostToolUse on `Edit`, `Write`, `NotebookEdit` | the touched path | none |
  | PreToolUse on `Bash` | the paths its calls name (`shell_calls`) | none |
  | `SessionStart` | the session's last STM paths; `main` | today's session-start recall |
  | `UserPromptSubmit` | STM's recent paths and the mode | the prompt text, for prompt recall and scan-prompt only (L571) |

- **The tool-event leg is built only inside ADR 0007's cost band**
  ([[refmatrix/adr-0007-instruction-architecture#dispatcher-cost]]): it rides the dispatcher's
  process and opens the replica only on a context's first touch of an area (a once entry keyed by
  the area, a file check before any open). 36.4 measures its added time on an `Edit` that delivers
  nothing new.
- **It never fails a call.** Any error ends at exit 0 with what could be built, counted by the
  dispatcher's failure counter ([[refmatrix/adr-0007-instruction-architecture#dispatcher-failure]]).
- **It is a verb** (read). In the hook's CLI twin it reads the replica in process; in the verb
  host it runs on the synchronous read lane beside the store it serves
  ([[refmatrix/adr-0008-two-tier-verb-host#lanes]]); the mod calls the same verb, a second
  transport for one selection (ADR 0007 `#split`).

### 6. One once-ledger, the held set, one delivery row {#once}

- **Key** (session, context = `agent_id` or `main`, item id, item sha): ADR 0007's key with
  `unit` widened to `item`. The sha is of what was delivered (the gist line or the unit's text),
  so a changed gist is a new delivery. {#once-key}
- **Home:** `stm/<session>.emitted/once/`, one file per key, through one helper that leaves
  `instructions.py` for the pool family. I1.b3's entries under `instructions/` are not read
  after the switch, so each live context gets each unit once more: the safe direction. The
  marker, its per-context file and the reset rules are 10.3's and I1.b2's, unchanged. {#once-home}
- **The held set** (plan-10's 48%): an item is not sent when the context holds it: a once entry
  newer than the context's marker; an id named on the always-on views the context loaded
  (`MEMORY.md` as rendered, read by `memory_index.named_ids`); at `SubagentStart`, the units the
  agent's `skills:` list preloads; an id the cue names. Held items are counted, not rowed. This is
  plan-10's 10.2 held set, built here. {#once-held}
- **The delivery row, schema 2.** ADR 0007's row with `unit` → `item`, `unit_sha` → `item_sha`,
  and three fields: `kind`, `mode` (the mode set, `+`-joined), `areas` (area ids). Per item:
  `injected`, `pointer`, `dropped_bytes`. Per select call: one `selected` row with the counts
  (candidates by area, by graph walk, cut by mode, held, sent, dropped), the bytes and the
  replica's age. No prompt, command or path text. A schema-1 row reads as kind `unit`; that is
  the row's `v` doing its job, not a shim. {#once-row}
- **The ledgers stay files, and the graph reads them back** (A1, L570). A subagent's hook writes
  them with no store write (ADR 0007 `#ledger`), and L570 exempts runtime logs from the
  file-and-store rule. A row names its item by the item's graph id, so 36.7's review joins
  deliveries to items, areas, Family and sightings in one query; 36.7 may fold delivery and use
  counts into the store as a derived linkage for ranking. {#once-graph}

### 7. The curator {#curator}

- **One verb, run by the lead at write time** (Q327). Its actions: classify (kind, form, facets,
  scope), match by mechanism, fold an amendment into its target (plan-34 G6), supersede with the
  trajectory line and the history move (plan-34 G7), resolve a contradiction (plan-34 G3),
  promote ([[#ladder]]), retire, and hold the budget. It uses plan-34's machinery and does not
  rebuild it. 36.3 names the verb against the existing `rmx_curate` and `curator`. {#curator-verb}
- **Match by mechanism is a graph query** (A1), not a text match: candidates are the items that
  share the new one's area (`scope-of`), Family and question cells, ranked by graph proximity
  (shared code entities their sightings name, `ppr.py`) and gist similarity (the model workers,
  when reachable). A match adds a `sighted-in` edge to the existing item instead of a new item.
- **It writes files, never the store only** (L570): a sighting is a `rel: sighted-in` line in the
  item's file (a new cell in a registry row), a fold or a supersede is plan-34's file move. The
  bridge then derives the store. Writes are the lead's, announced and backed up: repo files by
  git, the memory dir with its backup outside the dir
  ([[refmatrix/adr-0005-memory-dir-layout#asides]]).
- **Its write paths:** {#curator-paths}

  | write | who runs the curator | when |
  |---|---|---|
  | a memory written by hand or by `rmx memory add` | the lead | at the write |
  | a ch-bsd report's impressions | the lead | when persisting the report |
  | registry rows (agents write under ids the lead allocated) | the lead | at the merge that adds them |
  | GREEN's `spec issues:` lines; ch-bsd findings caused by a spec | the lead | at the release fold, which becomes the curator's promote |
  | an agent's L562 ask | the lead | when recording it in the brief's `## Amendments` |
  | an L-row | the lead | when writing it |

- **Agents propose, never write** (subagents are read-only on live stores and memory dirs): a
  summary's `pool:` line names a proposed item (gist, areas, Family or question, sightings); the
  lead's curator run reads it.
- **The daemon's pass after the bridge reports drift only** (Q327): items with no fields or
  invalid ones, scopes over budget, likely duplicates by mechanism, pending supersedes, edges
  whose target does not exist, and a store that differs from a rebuild of its files. Counted, said
  in one SessionStart line through `hook_reports`, and it changes nothing.
- **Lanes.** The verb runs on the host's write lane; a sweep over the whole pool is a submitted
  job ([[refmatrix/adr-0008-two-tier-verb-host#lanes]]).

**The one ladder** (Q328), the same for every kind: {#ladder}

1. **Sighting** (seen 1): recorded in its home (a registry row, a finding, a bullet, a `spec
   issues:` line). Indexed and pulled; not pushed as a lesson.
2. **Scoped lesson** (seen 2): the curator writes or confirms its gist, its `scoped-to` edges
   and its facets; select pushes it.
3. **Class fix** (seen 3, or a new row's `Prior` names it with class `check-gap`): a PATTERN file
   and a CLASS-FIX row, its own task, holding the next release (L382).
4. **Unit:** the class fix lands a check, a deny or an inject (`encoded-as`), and the lesson
   leaves the lesson step for the unit's binding (ADR 0007 `#principle` 5). **A new deny enters
   as `ask`** and becomes a deny only on the user's go.

The ladder never demotes. An item its owner already wrote as a lesson (an impression, a spec
lesson) or as a rule (a feedback memory) enters at that step with its recorded sightings. The
three hand ladders it replaces: PATTERN at the third sighting, a spec lesson moving to
`#general`, and a second `prose-only` row in a family opening a guard task. {#ladder-rules}

**The budget is an invariant of the pool, kept at write time.** {#budget} A scope cell (an area;
for an item with no area, its mode; else `general`) holds at most N pushable items (live rules
and lessons over the push threshold, not encoded). The curator refuses to add one past N until a
fold, a retirement or a promotion makes room; an existing cell over N is drift, reported. N is a
table value in `.claude/code-areas.md` (default 12 per cell, 10 for `general`; spec-lessons' 10 +
8 is today's precedent). Read-time caps stay as the backstop, and a cut there is a
`dropped_bytes` row (L564: a cap moves detail behind a pointer, never cuts what is needed).

### 8. What this amends {#amends}

ADR 0007's principle, its rules-in-files rule and its removal order are unchanged; this ADR
depends on them. A lesson is not a rule in ADR 0007's sense: a rule that gains a detector climbs
to a unit through [[#ladder]]. {#amends-lead}

| section | amended to | built in |
|---|---|---|
| ADR 0007 [[refmatrix/adr-0007-instruction-architecture#contract]] | **T11, scoped lessons**, joins the table: mechanism select's lesson step; trigger an agent start, a first touch of an area, a session start; once-marker the once-ledger; rows `injected`, `pointer`, `dropped_bytes`; size: a gist of at most 160 B, the step within its channel. T6's packer becomes select's knowledge step. T7's SubagentStart block becomes select's agent-start pack | 36.4, 36.5 |
| ADR 0007 [[refmatrix/adr-0007-instruction-architecture#dispatcher]] | `rules fire` decides enforcement as before, then calls select for everything it injects | 36.4 |
| ADR 0007 [[refmatrix/adr-0007-instruction-architecture#once]] | the key is per item; the home is `once/`; the held set ([[#once-held]]) | 36.4 |
| ADR 0007 [[refmatrix/adr-0007-instruction-architecture#cap]] | one ladder for every channel select serves ([[#select-pack]]) | 36.4 |
| ADR 0007 [[refmatrix/adr-0007-instruction-architecture#ledger-row]] | schema 2 ([[#once-row]]), read back by the graph ([[#once-graph]]) | 36.4, 36.7 |
| ADR 0007 [[refmatrix/adr-0007-instruction-architecture#pointers]] | `encoded-as` is an item's edge and its status; the memory keeps its file, leaves push and loses its index line | 36.2, 36.6 |
| ADR 0007 [[refmatrix/adr-0007-instruction-architecture#memory-index]] (with `#amend-13`) | the class maps, `IMPRESSIONS.md` and the `spec-lessons.md` sections are views over the pool; a class line renders gists, grouped by a field or an edge | 36.2, 36.6 |
| ADR 0007 [[refmatrix/adr-0007-instruction-architecture#context-review-report]] | its sections read the one ledger joined with the graph: delivery then use per kind, misses by class, the mode measure, the asks per brief and per spec | 36.7 |
| ADR 0005 [[refmatrix/adr-0005-memory-dir-layout#hooks]] | a memory with a pool `gist` has one line: the index hook is the gist, so the two cannot drift | 36.2 |

ADR 0007's `#amend-16` and ADR 0005's 2026-12-07 (b) entry point here; both bind when this ADR
is accepted. I1.g's D2 (three blocks) is amended to select's pack ([[#select-pack]]); 36.5
re-specs the task. {#amends-pointers}

## Consequences {#consequences}

- **One of each** (plan-36 `#measures`): one pool in the graph, one place vocabulary beside the
  mechanism and check facets, one ladder, one select verb, one once-ledger, one delivery row. The
  4 packers, the per-channel `k`, concept and section caps and the 5 taxonomies retire, each in
  the task that replaces it.
- **The graph carries the process** (L568): an item, its scope, its sightings and its guard are
  cells and edges, so `rmx query`, `rmx context` and `rmx neighbors` answer "what do we know about
  this area" across kinds, and select is set algebra plus a walk.
- **Edges gain attributes for every GMD doc,** not only the pool's (36.8): every `{...}` already
  written is kept from the next bridge run on.
- **Subagents get pushed context for the first time,** keyed by what they will change, with no
  daemon on the path.
- **A backfill is the price** (525 memory files, about 376 impression lessons, the spec lessons,
  16 PATTERN files, 619 registry rows). Lessons first, memories later, each pass counted (36.2).
- **The registry gains one column** (`Lesson`); Family, Prior and Guard are unchanged (L572).
- **The lead's write-time work grows** (Q327); the three hand ladders and the `IMPRESSIONS.md`
  and spec-lessons release folds go.
- **A new local file per project,** `.claude/code-areas.md`, a lint at commit, and an `in-area`
  linkage on every file entity.
- **Isolated agents** (another macOS user, their own store root) get no lesson step: the replica
  is the dev tree's. Their payload says so, as ADR 0007's consequences already say for their
  ledger rows.
- **A repeat at the switch:** moving the once entries to `once/` re-delivers each unit once per
  live context.
- **New engine modules** in one family, `pool` (ADR 0006 `#family`; no stem equal to a stdlib
  module, so not `select.py`), plus `code_areas`. The engine imports neither `cli` nor `verbs`.

## Alternatives considered {#alternatives}

- **Amend ADR 0007 instead of a new ADR.** Rejected. ADR 0007 decides how a *rule* reaches the
  model (1,260 lines, 15 amendments). This decides the data model and the selection for every
  kind of context, rules being one kind. As an amendment it would bury a new decision inside
  another; beside it, it depends on 0007's principle and amends eight named sections.
- **A header of fields** (this ADR's first draft: scope, strength, status and guard as frontmatter
  fields). Rejected by L569: relationships are edges, so the graph can walk them and a field
  cannot drift from the edge it restates.
- **A compiled pool file for select** (the first draft's snapshot). Rejected by L568: a second
  index beside the store, outside the graph. The read replica gives the same daemon-free read and
  is the graph.
- **Select through a daemon op.** Rejected: a daemon op is in the busy-or-down class (it can
  queue behind a lane or fall back to the writer, bug-633), and a push channel must not wait on
  it. The 4 of 4 "daemon busy" recalls measured here ran on 0.93.0, before bug-626 moved the
  recall op off the writer lock ([[#context-arch360]]); the class remains.
- **Edge attributes as a column on `entity_links`.** Rejected: it alters the hottest table and its
  upsert, the path of this project's DuckDB `ON CONFLICT` crashes, for a sparse need.
- **Scope from raw file globs, no named areas** (Q325's other option). Rejected: a lesson needs a
  node to be scoped to, a rename of a file must not orphan it, and the old taxonomies need
  something to merge into.
- **Family merged into areas** (the plan's first text). Rejected by L572: it is the mechanism
  axis; by file, 3 of 10 siblings are found, by mechanism 6 of 10.
- **The mode declared by the agent or the brief.** Rejected by L561; the role's declared mode is
  one signal of three, and the union governs when they disagree.
- **A mode that hides.** Rejected: the union and the shadow start are the guard (plan-36
  `#risks`).
- **Read-time caps per channel, as today.** Rejected: the budget belongs to the pool.
- **Prompt text as the selection cue.** Rejected by Q329; it stays only the knowledge query of
  prompt recall and scan-prompt (L571).
- **Every registry row pushed.** Rejected: 619 rows, most a single sighting; the ladder decides.

## Open questions {#open}

1. **A `guarded-by` test target.** The edge-attribute syntax, identity, `weight`, the row
   convention, the commit node, the shared `link_attrs` and the one rebuild-parity script are
   agreed with arch-350 (35.0 D2b and `#d2-edges-agreed`, 2026-12-07), ruled by L574 as
   amended by L575, and decided in [[#edge-attrs]]. Still open: a test is not a GMD node and `repo:tests/x.py::name` is a
   `rel-target-shape` warning today, so a `guarded-by` test target needs a code-reference form
   in a later GMD version, or the registry's text form (its `Guard` cell) until then. 36.2 reads
   the text form; nothing waits on this. {#open-syntax}
2. **Answered** (recorded in the brief's amendments and the rulings): the brief mapping lives in a
   new `code_areas` module and follows one hop to the specs and plans a brief names (plan-36
   36.1); prompt recall and scan-prompt are channels under select (L571), keeping the prompt as
   their knowledge query pending 36.7's comparison: for each, the delivered-then-used rate and
   the held share before and after the held filter, and a decision point on whether the prompt
   query stays; Family stays as the mechanism facet (L572). {#open-answered}
3. **Mode reorders, or cuts? Answered: reorders** (the user, L576, Q338 = a). L561 (the user) says the selection
   step intersects recall with the mode: candidates cut by mode before relevance ranks them.
   This ADR's [[#modes]] and [[#select-rank]] reorder kinds by mode and never exclude one. The
   evidence is rep-365's replay ([[plan36-replay-2026-12-07#mode]]): read as a kind filter, the
   mode lost 3 reached priors and gained 1 at 2 KB (11 to 9; architects lost their SA-8
   deferral impression, a builder a project fact), and it gained only by removing competitors; it never
   touched a salience row. **Recommendation:** reorder, as written. A mode's need is kept (its
   kinds rank first), the rows a cut loses are kept, and shadow mode (every weight 1) measures
   the order before any channel trusts it. A user answer of "cut" restores the intersection in
   [[#select]]'s candidate step and the kind column becomes "admits". The user chose reorder
   (L576). {#open-mode}

Left to measures, not to asks: the push threshold of 1 or 2 and the mode kind weights (36.5's
replay); the relevance order against the replay's bar ([[#select-replay]]); the tool-event leg's
cost (36.4); whether
SubagentStart fires for a named teammate (I1.g S7; a teammate reads its preloads by the line
fix-642 renders, bug-642), for 36.5.
{#open-measures}

## Implementation {#implementation}

| task | builds | first |
|---|---|---|
| 36.1 | the area table, the matcher, the lint, the brief mapping, the `in-area` membership, the `rmx_areas` verb ([[task-36.1-code-areas]]) | spec now; build first |
| 36.8 | edge attributes in the store ([[#edge-attrs]]): the bridge keeps them on every path, `link_attrs`, `weight`, `row` (one cell per listed row), `edge_facets` and their cells, inverse cells, the facts log, the rebuild-parity script widened to edges | after 36.0 and 35.0's parser; before 36.2 |
| 36.2 | the parser, the intrinsic fields and edges with the backfill (lessons, then memories), registry rows and L-rows as nodes, the `Lesson` column, the views | after 36.1, 36.8 and 35.0 |
| 36.3 | the curator verb, its write paths, the ladder, the budget, the drift report | after 36.2 |
| 36.4 | select on the replica, the graph walk, the mode detector (shadow first), the once-ledger move, the held set, the schema-2 row, the four packers' retirement | after 36.3 |
| 36.5 | I1.g as select's first slice: the union of the two scope legs ranked by relevance, accepted on rep-365's replay harness above its bar ([[#select-replay]]) | spec now (the replay is done) |
| 36.6 | always-on to target: `encoded-as` prose leaves push, `MEMORY.md` as a view | after 36.3 |
| 36.7 | `rmx review context` on the one ledger joined with the graph, with I1.i | with 36.4 |

{#implementation-table}

Constraints every task inherits: no production code before its spec is approved; tests through
the entry point (the generated hook command, the verb's CLI, the bridge on a throwaway store); a
feature's first build is RED and GREEN apart; a feature that changes shared code (store, bridge,
hooks) gets a ch-bsd pass at its merge (L559); every new failure path counted and said;
subagents never write the pool, a memory dir or the store. {#implementation-constraints}

## Amendment 2026-12-07: typed scopes and their fingerprints {#amend-scope}

**Status:** Accepted (the user, 2026-12-07, L589; written by ch-architect arch-0009a as Proposed,
on L581, L582, L584 and L585, with the lead's A2 to A10 folded in). It amends [[#pool-fields]], [[#pool-edges]], [[#pool-homes]],
[[#scope]], [[#select]] (cue and rank), [[#curator]], [[#ladder]] and [[#implementation]], and
36.1's merge table and node writer. Every item, of every kind, says where and when it applies
through **typed scopes** taken from a **closed topic list**; each typed scope records a
**fingerprint** when it is written, and the curator flags **drift**. {#amend-scope-lead}

rel: derives-from -> [[ledger-rulings#rulings]] {row="L572, L576, L581, L582, L584, L585, L586"}
rel: derives-from -> [[locator-forms-2026-12-07#for-bug-site]]
rel: derives-from -> [[plan36-replay-2026-12-07#misses]]
rel: derives-from -> [[plan36-replay-2026-12-07#ranking]]
rel: derives-from -> [[agent-brief-arch-0009a#amendments]]
rel: amends -> [[task-36.1-code-areas#merge]]
rel: amends -> [[task-36.1-code-areas#d9-graph]]

### S1. One typed scope for every item {#amend-scope-typed}

Every item (feedback, impression, project, reference and user memories, spec lessons, class
fixes, registry rows, L-rows, units) carries **one or more** typed scopes. "One typed scope"
(L582) is read as one scheme for every item, each item holding as many typed anchors as apply
(L582's "typed anchors"; A4). A typed scope is a `scoped-to` edge
([[#pool-edges]]); its **type** is the section of the list its target is in. There is one verb:
L581's `applies-when` is the `action:` type, not a second edge. {#amend-scope-typed-lead}

| type | target | it says | closed by |
|---|---|---|---|
| `code:` | an area `[[code-areas#<id>]]`; a symbol `[[code:<path>::<qualname>]]` (qualname `Class.method`, `function` or `<module>`, L582); a site: the symbol with `{line=<n>}` | where in the code | the area table (36.1); the symbol must resolve at `at` |
| `process:` | a listed process anchor, `[[process-v2#kinds]]` | which step of the process | the list's `process` section |
| `mechanism:` | `[[scope-topics#<family>]]` for the ten Families; `[[self-audit#q-real]]` ... `#q-power` for SA-1 to SA-10 | the defect's class, the check that catches it | the list |
| `action:` | `[[scope-topics#<action>]]`, a node holding one matcher in the bind form | the tool call it applies at (L581) | the list |
| `behavior:` | `[[scope-topics#<behavior>]]`, a node naming its detector or `none` | what an agent or the code does | the list |
| `other:` | `[[scope-topics#other]] {label="<text>"}` | anything else | counted, promoted by the curator ([[#amend-scope-list]]) |

{#amend-scope-types}

- **The who-targets stay.** A role node and a mode node remain `scoped-to` targets that select
  reads against `who` and `mode` ([[#modes-contract]] 5). They are not topics.
- **No `code:` scope means general** for the glob leg, as no area did ([[#select]]). A
  cross-cutting lesson is scoped by mechanism, action or behavior, never by the paths its
  example names (rep-365 lost four priors that way, [[plan36-replay-2026-12-07#misses]]).
- **`family` and `question` leave [[#pool-fields]]** (A5): they are `mechanism:` scopes, so
  one fact has one form. The registry's Family column (L572) and OPEN.md's `question` column
  stay as written and are read as those edges, as `File(s)` is read as `code:`; an impression's
  SA class is read the same way. The cells `family:<f>` and `question:<q>` become the `scope-of` cells of those nodes.
- **No writer coins a value.** A target outside the list, or a `code:` symbol that does not
  resolve at `at`, makes the item invalid: named, counted, not pushed, still pulled
  ([[#pool]]). An `other:` label is free text, counted.
- **The `code:` symbol form** (A2): a GMD 0.2 namespaced target, resolved by the bridge as
  35.0 resolves `[[commit:<sha>]]`; one it cannot resolve is counted and printed. It is the
  target form for code under every verb, not only `scoped-to`: a memory's `rel: implements` to a
  function lands today on a bare-name concept (bug-659's mechanism) and lands on the definition
  through this form. Any memory kind takes it, as a registry row does (A7).
  Ingest names a definition `<path>::<name>` today, the bare name (`defines` links it to the
  bare-name concept), so a method's class is not in the name: 36.9 resolves the qualname by its
  leaf and the def's line at `at` (meas-loc's structural address), counts a name two defs in one
  file share as ambiguous, and also lands the edge's mirror on the file entity, so the walk
  reaches the module. 36.1's `in-area` then reaches the item from its area by one join
  (`scope-of`, then `in-area`). The same form answers [[#open-syntax]]: a `guarded-by` test is
  `[[code:tests/<file>.py::<test>]]`.

### S2. The topic list {#amend-scope-list}

- **Home:** `.claude/scope-topics.md`, project-local GMD beside `.claude/code-areas.md`, on
  36.1 D1's pattern: the reader, lint and node derive are packaged, the list is the project's
  own, promoted to the template when a second project keeps one (ADR 0007 `#layers`). One `##
  <Type> {#<type>}` per type; under it one `### <title> {#<value-id>}` per value, holding its
  source, and for an action its matcher, for a behavior its detector. The `process` section is
  a list of wikilinks to the anchors it admits. {#amend-scope-list-home}
- **Nodes:** 36.1 D9's node writer, the one writer of vocabulary nodes, makes one concept per
  value (`scope-topics#<value-id>`) and resolves the refs pending on it. A `process:` value is
  the anchor's own node: `workflow/` docs are in the corpus; `.claude/skills/` anchors become
  nodes when 36.2 reads the unit homes ([[#pool-homes]]).
- **The matcher dialect is the bind's** (`event`, `tool`, `match` over the tool input's fields,
  `prefilter`, `where`; `instructions._bind_fires`). An action already held by a unit's bind
  names that unit and reuses its text: one matcher, one home.
- **Promotion from `other:`.** The curator counts labels (the `scoped-to.label` facet). A label
  on 3 or more items (the ladder's third sighting; a table value) is proposed to the lead as a
  value; on the lead's yes the list gains it and the curator rewrites those edges to it. Near
  labels are merged in the proposal, never by a writer.

**Seed values and their sources** (36.9 writes the list from this table; the matchers' text is
its spec's): {#amend-scope-seeds}

| type | seed values | source |
|---|---|---|
| `mechanism:` | the ten Families: `test-isolation`, `graph-consistency`, `daemon-concurrency`, `silent-failure`, `generated-config`, `budget-latency`, `retrieval-ranking`, `memory-session`, `docs-process`, `other`; SA-1 to SA-10 | `.claude/rules/bug-registry.md` (Family, L272); `self-audit` `#q-real` to `#q-power` |
| `process:` | `process-v2#kinds`, `#bugs`, `#testing`, `#review`, `#go-no-go`, `#spec-feedback`, `#bookkeeping`, `#measure`; `orchestration#planning`, `#task`, `#release`, `#reports`; `release-deploy#checklist-release`, `#checklist-deploy`; `brief#checklist`; `bsd-pass#checklist-lead`, `#severity`, `#patterns`, `#docs`; `claude#git-workflow`, `#test-discipline`, `#session-start` | the process docs' anchors that briefs and rulings cite |
| `action:` | `bash-background` (`run_in_background: true`); `bash-test-run` (pytest, `scripts/lane-*`); `bash-git-ref` (a ref- or tree-changing git verb); `bash-git-merge`; `bash-git-push`; `bash-store-write` (an `rmx` verb that writes a store); `bash-service-restart` (`rmx daemon`, `rmx hub`, `launchctl`); `bash-deploy-pull` (git in the deploy tree); `bash-live-store-read` (a command naming `.refmatrix/catalog`); `edit-src`, `edit-templates`, `edit-tests`, `edit-memory-dir`, `edit-generated` (`.claude/settings.json`, `.claude/hooks/**`), `edit-version` (Edit, Write, MultiEdit, NotebookEdit under those paths); `agent-dispatch` (Agent); `send-message`; `turn-end` (Stop, SubagentStop) | the tool names and call shapes the rulings and units name: bug-487 and L580 (1); `claude#test-discipline` rule 9; the `deploy-from-master` trigger; L580 (3); PROJECT_PROFILE `#corpus`; the services and deploy classes; L581's three examples; the release gates |
| `behavior:` | `idles-on-background-run` (detector: `scripts/utilization.py`'s queued check); `edits-one-file-thrice` (STM tool events); `runs-tests-inline` (the test-to-file hook's ledger); `writes-live-store-as-subagent` (the ask ledger's store rows); `skips-orient-first` (a transcript with no recall before the first write); `fixes-site-not-class`, `tests-helper-not-entry`, `probes-fixture-not-real`, `defers-on-paper`, `measures-idle-not-busy`, `claims-without-evidence`, `explains-away-a-failing-guard` (detector `none`) | L582's two examples; the impression classes' lessons (`quoted-line-sibling` SA-3, `tests-bypass-wiring` SA-2, `probe-real-dirs-not-fixture` SA-1, `registry-row-deferral` SA-8, `cost-measured-idle` SA-5); the `evidence` and `tests` feedback classes; `.claude/rules/bug-registry.md`; the ch-architect overlay's orient-first |
| `other:` | none | written by writers, counted |

{#amend-scope-seeds-table}

A behavior is an act a transcript or ledger can show; a mechanism is the defect's class. A
behavior whose detector is `none` is a candidate for one, as an action is for a check.

### S3. Fingerprints {#amend-scope-fp}

Every typed edge carries `at=<sha>`, the repo commit its scope was confirmed against, and the
type's `fp` where it has one (A6: both, so the daemon's pass compares in the store and the lead
reads a diff from `at`). **`at` is the repo's HEAD when the item was written,** never the
curator's run time: a change between the write and the curation would otherwise be invisible.
The write path stamps it: the writer runs the one recorder, which prints the whole `rel:` line
with `at` (the HEAD of the tree the writer stands in; a branch sha stays reachable, branches are
never deleted) and `fp` (a `code:` site's literal and address by bug-site.py's code, L584),
and pastes it. Why stamp, not derive from the write time (`git rev-list -1 --before=<written>
master`): a memory's `created` and `updated` are dates, so a derived `at` is day-granular (the
same-day ambiguity rep-365 met at bug-249), the memory dir is not in git, and a clone's
writer stands on a branch, not on master. Derivation is kept only for items written before the
recorder ([[#amend-scope-backfill]]). The curator re-records both only when it re-confirms. They are edge
attributes in the file (36.8), since the target's state at write time cannot be derived later
from the file alone (L570). {#amend-scope-fp-lead}

| type | `fp` | drift, and how it is found |
|---|---|---|
| `code:` area | none | an id the table lacks or aliases: 36.2's lint |
| `code:` symbol or site, on any item kind (A7) | the two layers meas-loc kept (A6): `literal=`, the locator text (L583) of the site's line, or of the def line when the scope names a symbol and no line; and `addr=`, the structural address (the qualname and the statement's path in its syntax tree). A non-Python `code:` site has the literal only: it has no structural address | when `<path>::<qualname>` no longer resolves at HEAD, or the literal is not in its body, meas-loc's re-find ([[locator-forms-2026-12-07#for-bug-site]]): the literal (`moved`), then the structural address (`changed, candidate`, with its score). **A literal miss is the drift flag** (A2); `gone?` keys on it, never on the resolver's silence. No winnowed or MinHash fingerprint as `fp`: L3 is at most a scored candidate; no `git log -L` |
| `process:` | the first 12 hex of sha256 over the anchor's section text, whitespace collapsed (the block the anchor owns, to the next heading of its level or higher) | the bridge keeps each anchor node's current section hash; `fp` differs: `possibly stale: <anchor> changed since <at>` (helix's "last worked" is the precedent); anchor gone: dangling |
| `action:` | 12 hex of the matcher's text | the topic's matcher changed since `at`: re-confirm. The matcher's own health is measured by replaying recorded transcripts' tool calls (L585): calls matched per window (0: dead) and its share of that tool's calls (breadth) |
| `behavior:` | `<detector>@<12 hex of its definition>`, or `none` | the detector changed or went; a detector that never fired in the window is reported |
| `mechanism:` | none: the label is the fingerprint | a label the list lacks: invalid |
| `other:` | none | counted for promotion |

{#amend-scope-fp-table}

- **The item's own text** gets a MinHash for the same rule restated (L585): derived by the
  bridge from the file (a function of the file, so not written in it), pairs over a threshold
  reported as duplicate, amend or supersede candidates beside memory compile's clusters. It
  reports and never acts. meas-loc's negative result was on function bodies as sibling finders
  (AUC 0.61 against same-file pairs), not on restated rules; question Q3 asks whether it is
  measured first.
- **The code re-find is one implementation:** POP row wh's `scripts/bug-site.py` (0.94.0)
  builds L1 then L2; 36.9's recorder needs both at write time (A7), so 36.9 moves them into the
  engine (`pool` family) and the script becomes its thin CLI. No second re-find.

### S4. The drift flag, and who acts {#amend-scope-drift}

- **Drift is computed, never stored.** The bridge keeps each anchor's section hash and each
  topic's matcher and detector hash on their nodes (derived from the files, like any column).
  A comparison of an edge's `fp` with its target's current value is then a read of the store:
  the daemon's pass after the bridge counts the mismatches by type in its one SessionStart line
  and changes nothing ([[#curator]]), and select makes the same comparison for the items it
  sends. The code re-find and the matcher replay need git and transcripts: they run in the
  curator's sweep, a submitted job ([[#curator]] lanes), at each release's review and on the
  lead's call, and report.
- **Select still delivers an item whose `fp` differs,** its line marked `[drift <type> <at>]` (at most 24
  B), as helix annotates a stale retrieval (question Q5). Drift never drops an item (L564).
- **The lead acts, through the curator,** one decision per flagged item: **re-confirm** (new
  `at` and `fp`: the rule still holds), **amend** (rewrite, then re-confirm), **supersede** or
  **retire** (plan-34 G7; a `gone?` code scope is an L577 withdraw candidate). The decision is
  the file's change, in git or the memory dir's backup ([[#curator]]).

### S5. The task side: what select reads at each event {#amend-scope-select}

The item side is typed by its writer; the task side is typed by what the context is doing.
Process and action are known exactly at the tool call; mechanism is not (L582).
{#amend-scope-select-lead}

| type | `SubagentStart` | `PreToolUse` / `PostToolUse` | `SessionStart`, `UserPromptSubmit` |
|---|---|---|---|
| `code:` | the brief's areas and modules (36.1 D6); a symbol it names (`path::qualname`, `module.Name`) | the touched path's area and module; on an `Edit`, the qualname enclosing `old_string` (L586's anchor; its call-graph expansion stays a row-7 candidate, L587) | STM's recent paths |
| `process:` | the brief's `Kind of work:` line and the process anchors it names; the role | the gates and skills this context was given; the process an action topic names | the session's gates and skills |
| `action:` | none: nothing is acting yet | **exact:** the call run through every action matcher (the bind dialect) | none |
| `mechanism:` | only from an item the brief names (a `bug-NNN`, an L-row, a finding id): that item's own | none | none |
| `behavior:` | none | a behavior whose detector reads the context's STM tool events inside ADR 0007's cost band (`edits-one-file-thrice`) | none |

{#amend-scope-select-table}

- **Mechanism is never inferred from files.** rep-365's A5 tagged a cue with the Families of
  every registry row naming its files: the tag was broad, and BM25 fell from 8 to 6 at 2 KB
  ([[plan36-replay-2026-12-07#ranking]]).
- **Process detection is the mode detector's** ([[#modes-contract]]): one detector, one
  contract (one source per signal; a process topic declares its signals in the list), shadow
  first. Two detectors over the same signals would drift.
- **Candidates:** the union of [[#select]]'s two legs, plus each item whose `action:` matcher
  fires on this call, plus each item scoped to a detected process. No type excludes a
  candidate, as no mode does (L576).
- **Rank** (amends [[#select-rank]]): an exact `action:` match first (the call is the cue; such
  an item is a check candidate, L580), then a `process:` match, then the relevance order 36.5
  pre-registers. rep-365's post-hoc split block (19 of 46 at 4 KB, [[plan36-replay-2026-12-07#ranking]])
  is a hypothesis, not a result. **Both tiers start in shadow,** recorded on the row and not
  applied, until 36.4's transcript replay (action) and 36.5's harness with the backfilled
  scopes (process) measure them, as the mode weights do.
- **Once per context still holds:** an action-scoped item is sent at its first matching call
  in the context, then held ([[#once-held]]).
- **The delivery row** ([[#once-row]]) gains `scopes`, the typed ids that matched: an action's
  id, never the command's text.

### S6. Existing items: the backfill {#amend-scope-backfill}

Inside 36.2's backfill, lessons first and memories later ([[#consequences]]): {#amend-scope-backfill-lead}

1. **Mechanical, counted, no review.** Registry rows: Family to `mechanism:`; a wh-form site to
   a `code:` site; a path-only `File(s)` cell to its area. L-rows: the paths they name to areas,
   the process anchors they cite to `process:`. Impression bullets: their SA class
   (`reference_impression_classes`) to `mechanism:`. Spec lessons: their subject to an area
   (36.1's merge table). PATTERN files: their Family and SA class. Feedback memories: their class
   to areas and modes (36.1's merge table).
2. **Proposed by a script, no model call.** For every memory and lesson, a pass matches the
   item's text against the list: the anchors it cites (`process:`), the tool names, flags and
   paths an action matcher's own fields name (`action:`), a behavior's named phrases, and the
   `path::qualname` tokens that resolve (`code:`). It writes one row per (item, value) with the
   evidence span to a proposal file under `workflow/`. An item with no proposal keeps its
   mechanical scopes and is counted.
3. **Reviewed by the lead, by type.** Every `action:` proposal (an action makes a check
   candidate, L580); `process:` and `behavior:` by a sample of 20 rows per value, accepted whole
   at 18 of 20 or better, else row by row. The curator then writes the edges. An item written
   before the recorder has no write-time HEAD, so its `at` is derived from its write time
   (`git rev-list -1 --before=<updated, else created> master`, day-granular, said on the
   edge as `at-derived=1`) and its `fp` is computed at that `at`, so a change since the write
   shows as drift at once. Agents may run the proposal pass; they never write the pool.
4. **The cost** (counted at `411815bc`): the memory dir holds 467 files outside the save-states
   (192 project, 148 feedback, 41 reference, 86 impression ledgers holding about 376 lessons);
   642 registry rows; L-rows to L587; 16 PATTERN files. Save-states take no scope. At about two
   proposals per memory and lesson, the review reads about 1,700 lines of about 100 B (170 KB),
   the action share whole and the rest by samples. 36.2 measures the real counts on a dry run
   and reports them before any write.

### S7. The memory frontmatter rule {#amend-scope-memory}

For the lead's edit of `~/.claude/MEMORY-RULES.md` after approval: {#amend-scope-memory-lead}

- `pool:` keeps `gist` and `form`; `question` leaves (it is a `mechanism:` scope).
- Under `#root`, one `rel: scoped-to -> [[<target>]]` line per typed scope, the target from
  [[#amend-scope-types]], printed whole by the recorder at write time with `at` and `fp`
  ([[#amend-scope-fp]]; for `code:` the qualname, `literal` and `addr`, A7), pasted, never
  composed by hand. An item with no typed scope is knowledge only until the curator scopes it.
- `scoped-to` joins the memory verbs (MEMORY-RULES `#edges`). The single-file memory lint shows
  a target in the repo as a `dangling-doc` warning (a cross-tree link); 36.2's lint, which reads
  the list, judges closed-list membership.

```markdown
rel: scoped-to -> [[scope-topics#bash-background]] {at=<sha> fp=<12 hex of the matcher>}
rel: scoped-to -> [[scope-topics#idles-on-background-run]] {at=<sha> fp=<detector>@<12 hex>}
rel: scoped-to -> [[process-v2#testing]] {at=<sha> fp=<12 hex of the section>}
rel: scoped-to -> [[code:<path>::<qualname>]] {at=<sha> literal="<locator text>" addr="<structural address>"}
```

{#amend-scope-memory-example}

### S8. What 36.1 and plan 36's later tasks change {#amend-scope-tasks}

| task | change |
|---|---|
| 36.1 | amended in place: the merge table maps an SA class to `mechanism:`; D9's node writer is the one writer of vocabulary nodes, which 36.9 calls; nothing else |
| 36.9 (new; after 36.1 and 36.8, before 36.2; A3) | `.claude/scope-topics.md` with its seeds, its reader and lint (an unknown type, a duplicate id, a value with no source, an action whose bind does not parse), its nodes through 36.1 D9's writer; the `[[code:<path>::<qualname>]]` target under every verb (A2); the one recorder, a verb that prints a typed scope's whole `rel:` line with `at` and `fp`, with wh's L1 and L2 moved into the engine behind it; the current hashes the bridge keeps on anchor and topic nodes; `edge_facets` `scoped-to: [label]` |
| 36.8 | none: `at`, `fp`, `line`, `literal` and `label` are attributes like any other |
| 36.2 | typed scopes read from every home; `family` and `question` retire into `mechanism:` edges; the backfill of [[#amend-scope-backfill]]; invalid typed scopes in its lint |
| 36.3 | classify writes typed scopes with `at` and `fp`; `other:` counting and promotion; the drift pass and the sweep ([[#amend-scope-drift]]); an action-scoped item at step 2 or later listed as a check candidate, its matcher the unit's bind, a deny entering as `ask` ([[#ladder]]) |
| 36.4 | the action match at tool events; process detection in the mode detector; both tiers in shadow; `scopes` on the row; the matcher replay over recorded transcripts as its measure |
| 36.5 | the `SubagentStart` task side of [[#amend-scope-select-table]]; its replay with the backfilled scopes, pre-registered |
| 36.6 | the views group by typed scope |
| 36.7 | deliveries joined with typed scopes; drift counts; `other:` label counts; the matcher replay's numbers |
| 36.10 (only if the user takes Q7 (a); after 36.9) | the `# rel:` block in Python and shell files: ingest parses it into edges from the file's entity, the GMD gate checks its targets and its place, and its drift is `process:`'s, with `at` from the commit that last touched the line ([[#amend-scope-questions]] Q7) |

{#amend-scope-tasks-table}

### S9. Alternatives rejected {#amend-scope-alternatives}

- **Free topics.** Rejected by L582: they drift into near-duplicates.
- **Tags inferred for the task from its files.** Rejected on rep-365's A5 ([[#amend-scope-select]]).
- **`applies-when` as a second verb.** Rejected: one typed scope (L582); the action is a type.
- **A scope header in frontmatter.** Rejected by L569, as in [[#alternatives]].
- **Embeddings or a hash of the text as a code identifier; `git log -L`; a MinHash sibling
  finder.** Rejected by L584 and meas-loc ([[locator-forms-2026-12-07#for-bug-site]]).
- **A second detector for process.** Rejected: the mode detector reads the same signals.

### S10. Questions for the user {#amend-scope-questions}

Each with its options and the pick. Q1, Q2 and Q6 were answered by the lead (A2, A4, A5 in
[[agent-brief-arch-0009a#amendments]]); the user's open list is Q3, Q4, Q5 and Q7.
{#amend-scope-questions-lead}

1. **Q1 The `code:` symbol form. Answered (A2):** (a) the namespaced target
   `[[code:<path>::<qualname>]]` under every verb ([[#amend-scope-typed]]).
2. **Q2 How many typed scopes an item holds. Answered (A4):** (a) one or more, one scheme.
3. **Q3 The item-text MinHash.** (a) build it as L585 says, report-only; (b) measure it first
   against memory compile's clusters on a copy of the live pool and build it only if it finds
   pairs they miss. **Pick (b):** meas-loc found MinHash added nothing a qualname did not give.
4. **Q4 The global behavior store.** (a) its memories stay outside plan 36's pool (recall only)
   until a later plan; (b) they take typed scopes from a packaged seed list now. **Pick (a):**
   this ADR is silent on it, and the list is project-local.
5. **Q5 A drift-flagged item in select.** (a) delivered with its mark; (b) ranked below
   unflagged items; (c) held back until re-confirmed. **Pick (a)** (L564; helix's precedent).
6. **Q6 `family` and `question`. Answered (A5):** (a) retired into `mechanism:` edges; the
   registry's Family column and OPEN.md's `question` column are read as those edges.
7. **Q7 A header block of outbound `# rel:` edges in code files** (A8, shaped by A9). Today no
   code file carries a `rel:` line; a doc names code, never the reverse. {#amend-scope-q7}
   - (a) **A compact `# rel:` block.** Contiguous `# rel: <verb> -> [[target]]` lines, one edge
     per line, no banner, no blank line, no prose, no attributes. It never starts at line 1: it
     sits after the shebang and encoding lines and, in Python, after the module docstring,
     before the first import, so tools that read a file's first lines are untouched. No `id`
     and no per-function anchor: the path and the qualname identify. The edges leave the file's
     entity, and their inverse cells make them walkable from the ADR, spec or ruling back to the
     module. A stale `implements` takes `process:`'s drift flag, its `at` the commit that last
     touched the line (git blame), so the line needs no `at` or `fp` of its own. Costs: ingest
     parses the block from Python and shell comments; the GMD gate checks its targets and its
     place (a block after the first import, or with a gap, is a finding); task 36.10.
   - (b) **Docs only.** The spec, ADR or ruling names the code with `[[code:<path>::<qualname>]]`
     (A2) and the inverse cell gives the walk back. No ingest change, but the module's reader
     does not see what it implements, and nothing flags a module whose ADR changed.
   - (c) **A sidecar map** (path to targets) in one file. Rejected: a second index beside the
     graph (L568).
   - **Pick (a),** after 36.9 so it reuses the `code:` resolution and the section hash. Python
     and shell first; a file type with no comment syntax the ingest knows takes no block.

**Answered by the user, 2026-12-07 (L588):** Q3 (b), Q4 (a), Q5 (a), Q7 (a), each the pick above. The user accepted the amendment the same day (L589). {#amend-scope-answers}

## Amendment 2026-12-08: the agent-start lesson block is the split block {#amend-split}

**Status:** Accepted (the lead, 2026-12-08, at 36.5's spec approval; written by ch-architect
arch-365 as Proposed, on L616, L617 and L619). It amends [[#select]] (its source, its scope legs and its rank, for `SubagentStart`
only), [[#select-replay]], [[#select-pack]], [[#once-row]], [[#implementation]] and
[[#amend-scope-tasks]]. {#amend-split-lead}

rel: derives-from -> [[ledger-rulings#rulings]] {row="L614, L615, L616, L617, L619, L620"}
rel: derives-from -> [[plan36-confirm-2026-12-08#decision-list]]
rel: derives-from -> [[agent-brief-arch-365#amendments]]
rel: specifies -> [[task-agent-start-context#d9]]
rel: amends -> [[refmatrix/adr-0007-instruction-architecture#amend-8]]
rel: amends -> [[refmatrix/adr-0007-instruction-architecture#cap]]

- **The decision** {#amend-split-decision}: for `SubagentStart`, the lessons step of
  [[#select-pack]] is the split block ([[task-agent-start-context#d9]]): half the bytes by the
  scoped strength order (36.1's areas, with `process`, `gmd-docs` and the `shared` files as no
  area; tier, strength, overlap, id), half by BM25 of the item against the cue text over the
  whole pool, deduplicated, B in all (4,096, 6,144 or 8,192 B, the knob
  `hook_budget.AGENT_START_BLOCK_BYTES`, set by meas-struct's pre-registered rule, L619, L620), one
  header line, lines `- <gist> (<id>)`. No mode
  weight (the mode is recorded, [[#modes-contract]] 6), no push threshold, no held set, no kind
  label. Built by 36.5 on the agent-start pack, before `select` exists.
- **Why:** the user's L616, on the 89-row confirmation: the split block beat the unscoped
  block, 32 against 17 of 89 at 4 KB (p = 0.0059), and scoping alone, typed scopes and the graph
  orders did not ([[plan36-confirm-2026-12-08#answer-list]]; L614, L615). [[#select-rank]]'s
  relevance-first order and its two scope legs were never measured above that bar.
- **What it amends:**
  - [[#select-source]]: the agent-start block reads the items' home files, not the replica, until
    36.4; neither path calls the daemon. When 36.4 moves it to the replica, a rebuild from the
    homes reproduces its items first (L570).
  - [[#select]]'s scope legs and [[#select-rank]]: for `SubagentStart` there is no graph leg, the
    relevance half is unscoped, and the strength half is strength-ordered within its tier, by
    measurement. Other events keep [[#select]] as written until their own replay.
  - [[#select-replay]]: the bar for any change to the agent-start block (its halves, dedupe,
    orders, fill or cue) is the split block's reach on the confirmation's rows at the shipped B
    (32 of 89 at 4 KB with the replay's areas), in a pre-registered replay.
  - [[#select-pack]]: at `SubagentStart` the pack is units, then lessons; the knowledge (the
    primer's top) comes at the agent's first tool call, a PreToolUse `context` once per
    `agent_id`, held where the agent's loaded instructions already hold it (L620, probe P12,
    [[task-agent-start-context#d14]]); the ladder cuts lessons from the block's end.
  - [[#once-row]]: schema 2 adds `counts` (an object, on the `selected` row only) and `name` (the
    Agent call's `tool_input.name`, an id) to the keys it lists.
  - ADR 0007 [[refmatrix/adr-0007-instruction-architecture#amend-8]]'s "the brief's recall is
    made by the parent" now reads "the brief's split block": the parent builds what needs the
    prompt, bounded, and SubagentStart reads files only.
  - ADR 0007 [[refmatrix/adr-0007-instruction-architecture#cap]]'s proposed `agent_start` of
    9,000 B is the SubagentStart command's whole budget, `HOOK_COMMAND_BUDGET_BYTES`: the
    command has no other channel, and an 8 KB block must fit beside the units.
  - [[#implementation]]'s 36.5 row and [[#amend-scope-tasks]]'s: 36.5 builds the agent-start
    pack with this block in 0.95.0 or later (L617), measured live after it ships. The
    `SubagentStart` typed-scope task side is not 36.5's while the scope work stays stopped (L614,
    L616); it is 36.4's if the scope gate re-opens.
- **What 36.4 keeps** is [[task-agent-start-context#d12]]: the block byte for byte, the rows, no
  daemon on the path, the mode recorded only, the delivered items held for later channels.
- **Consequences:** two read sources for one pool until 36.4 (the homes for `SubagentStart`, the
  replica for the rest), bounded by 36.4's parity step; the block's weak held-out evidence (13
  against 9 on the 43 new rows) is checked by the live measure
  ([[task-agent-start-context#d11]]), not assumed.
