---
gmd: "0.1"
id: plan-36-context-exposure
title: "Plan 36: one mechanism for exposing context: a typed pool curated at write time, selected by event, who, mode and scope"
tags: [plan, context, memory, injection, lessons, agents]
metadata:
  node_type: plan
  status: approved
  created: 2026-12-07
---

# Plan 36: one mechanism for exposing context {#root}

rel: implements -> [[plan-of-plans#queue]]
rel: derives-from -> [[context-exposure-inventory-2026-12-07]]
rel: depends-on -> [[refmatrix/adr-0007-instruction-architecture#principle]]
rel: derives-from -> [[ledger-rulings#rulings]]

**Why.** The user, 2026-12-07 (L557): "we need a unified mechanism/pattern for exposing memories,
feedback, impressions, etc at the right time, intelligently scoped content selected from the pool
of applicable context, and with the ongoing content managed at write time". ctx-inv's inventory
measured the cost of not having one: about 20 delivery mechanisms over 7 pools, with 4 packers,
6 ledgers, 5 scope taxonomies and caps in 6 units, and nothing selects across kinds. The lead gets
about 84 KB of always-on text against ADR 0007's 17.8 KB target, while every measured delivery
miss is in a subagent, to which nothing is pushed by relevance. Salience misses (the prior was
in hand and did not stop the defect) now outnumber retrieval misses, and check-gap (a known
lesson with no guard) is the largest class after novel. {#why}

## Rulings this plan carries {#rulings}

- **L557:** one mechanism, scoped selection from one pool, content managed at write time.
- **L561:** recall is intersected with the mode of operation, read from STM; the plan names
  the modes, how each is detected and what each admits ([[#modes]]).
- **L562:** agents ask the lead where their sources are silent or disagree; the asks per brief
  and per spec are an input to the curator and a measure of this plan ([[#measures]]).
- **L564:** a cap that would cut what the work needs is exceeded; under this plan, budgets are
  invariants of the pool kept at write time, and read-time caps are a backstop.
- **L565 (Q325-Q330):** named code areas defined by file globs as the one scope vocabulary;
  each item's header in its file's frontmatter (a registry row's columns are its header); the
  curator run by the lead at write time through one verb, agents proposing in their summaries
  and a daemon pass reporting drift only; one promotion ladder (seen twice: a scoped lesson;
  three times or a check-gap: a class fix, then a unit, a new deny entering as `ask` until the
  user's go); scan-prompt stays off and prompt text is no cue unless L423's comparison earns it;
  I1.g re-specced now as the selection step's first slice. {#rulings-list}

**Constraints kept** (ADR 0007; a task that breaks one amends the ADR first): enforce, then
inject at the trigger, then one always-on line, and recall is never a rule's only delivery; rules
live in repo files, not the memory partition; once per context keyed by agent_id, delivering
again when in doubt; every delivery writes a row and no prompt text enters a ledger; each hook
command under 9,500 B, most important first, labelled by kind; subagents are read-only on live
stores; a skipped or folded item is counted and named; the mod is a second transport for the
same selection. {#constraints}

## The design {#design}

Three parts compose (the inventory's shapes 1-3): one **pool** of typed items is the data model,
the **curator** is the write path, **select** is the read path. {#design-lead}

1. **The pool.** Every piece of applicable context is an entity with a few intrinsic fields,
   `kind` (feedback, impression lesson, spec lesson, registry lesson, class fix, ruling, unit,
   fact), `form` (rule, lesson, procedure, fact) and `gist` (one imperative line, "a change that
   does X → do Y"), and its relationships are attributed edges (L569): `scoped-to -> [[area]]`
   (and roles, events), `sighted-in -> [[finding or row]] {date, level}`, `guarded-by` or
   `encoded-as -> [[unit or test]]`, `supersedes` / `amends`. `strength` (the sightings) and
   `status` (live, superseded, retracted, encoded, history) are derived from the edges, never
   kept as fields. Files stay with their owners and are the source: every field and edge attribute is written in
   the file, and the bridge derives the store's copies (36.8), so a rebuild from file content
   alone reproduces them (L570) and one graph query selects across kinds (L568). The class maps,
   `IMPRESSIONS.md` and `spec-lessons.md` become views over the header. {#pool}
2. **The curator** runs on every write path (a memory add or the bridge, a ch-bsd report, a
   registry row, GREEN's `spec issues:` line, an agent's L562 ask, an L-row): classify (kind,
   form, scope); match by mechanism, raising the strength of an existing item instead of adding
   a duplicate; fold an amendment into its target and move a superseded item to history
   (plan-34's G6, G7); promote by the one ladder; retire what is encoded or retracted; keep a
   budget per scope as an invariant, forcing a fold past it. The lead runs it; the daemon's pass
   after the bridge reports drift, counted, and changes nothing. {#curator}
3. **Select** is `select(event, who, mode, cue)`, and every push channel calls it. It returns
   one labelled pack in order: enforcement as today (deny, ask, gate); the gists of live lessons
   whose scope meets the cue's scope and whose kind the mode admits, ranked by strength;
   relevance recall for knowledge; one pointer line for the rest. One once-ledger (plan-10's
   10.3 emitted dir, extended from units to every item) keeps an item already held from being
   sent again; one delivery-row schema (the instruction ledger's, `unit` widened to `item`)
   feeds the review. The cue is the brief plus its named files for an agent start, the tool and
   its arguments or the touched path for a tool event, never the prompt text (Q329). Prompt recall
   and scan-prompt (back on once 34.2's strip ships, L571) are channels under `select`: the
   prompt text is only their knowledge query, under the one packer and held filter. {#select}

## Modes of operation {#modes}

L561: "there are definite operational modalities there have different recall needs". A mode is
read from STM and the event, never declared by the agent: the agent type (its role), the gate or
skill active in the context, and the last tools and paths. When the signals disagree or are too
few, select takes the union of the candidate modes (ADR 0007's "when in doubt, deliver again"):
a mode narrows what is sent; it never hides a rule. {#modes-lead}

| mode | detected by | admits first |
|---|---|---|
| **building** | `ch-builder`; `dispatch-red-green` or `mutation-loop` active; edits under `src/` or `tests/` | lessons scoped to the touched areas, the test discipline, registry siblings by mechanism and Family, the area's class fixes |
| **reviewing** | `ch-bsd`, `ch-code-reviewer`; `bsd-pass` active | the SA classes' impressions, PATTERN files, recurring registry rows, earlier findings in the range's areas, open `OPEN.md` rows |
| **specifying** | `ch-architect`; `spec-lessons` active; writes under `workflow/plans/` | spec lessons for the subjects' areas, the rulings and specs that touch them, the area's open questions |
| **orchestrating** | the lead; Agent, SendMessage, merges, POP and ledger writes | rulings, open questions, POP state, the feedback classes on agents, briefs and bookkeeping, the asks tally |
| **releasing** | `release-version-gate` or `release-deploy-gate` fired; version bumps, deploy-tree pulls | the release and deploy checklists, open findings and CLASS-FIX rows, deploy and live-store lessons |
| **debugging** | a failing test, a non-zero exit or a stack trace in the last tool results; `rmx daemon` or log reads | registry rows by mechanism for the failing area, the area's recent commits, live-store and daemon lessons |

{#modes-table}

36.0 fixes the table's contract (the signals and their precedence); 36.4 builds the detector
and measures it on recorded sessions before any channel trusts it. {#modes-build}

## Tasks {#tasks}

| id | task | kind | when |
|---|---|---|---|
| 36.0 | **ADR:** the pool's header, the scope vocabulary, the modes and their detection contract, `select`'s contract and pack order, the one once-ledger and delivery row, the curator verb and its write paths; an amendment of ADR 0007 or ADR 0009 beside it (the architect's call), stating which ADR 0007 sections it amends | ADR (ch-architect) | now |
| 36.1 | **Code areas:** the named areas with their globs (spec subjects merged into them; the registry's Family kept as the mechanism facet and the SA rubric as the question facet, L572); every tracked file under `src/`, `tests/`, `scripts/` and the templates maps to an area, checked by a lint; a new `code_areas` module maps a brief's named files, and those of the specs it names (one hop), to areas (`brief.py` is the memory-brief detector, not agent briefs) | feature (spec) | spec now; build first |
| 36.2 | **Items and their edges, and the first backfill:** the intrinsic fields in GMD frontmatter, the relationships as attributed `rel:` edges (L569), linted; backfilled first for the lesson pools (impressions, spec lessons, PATTERN files, registry rows' `Guard` / `Family` / `Prior`), then feedback memories; `IMPRESSIONS.md`, `spec-lessons.md` and the class maps rendered as views; the parser reads `spec-lessons.md`'s wrapped bullets, which 36.5's ported line rule finds 0 of (36.5 risk 8) | feature (spec) | after 36.1 and 35.0 |
| 36.3 | **The curator verb:** classify, match by mechanism, fold and supersede (plan-34's G6 fold half and G7's history move, used not rebuilt), the ladder with ask-first denies, retire, the per-scope budget; the write paths in [[#curator]] call it; the daemon's drift report; replaces the `IMPRESSIONS.md` hand fold, the spec-lessons release fold and the three hand promotion ladders. The spec settles the name against the existing `curate` and `curator` verbs Every memory file it writes declares `gmd: "0.2"` (L593, [[task-36.9-typed-scopes#d10-writers]]). | feature (spec) | after 36.2 |
| 36.4 | **Select, the mode detector, the once-ledger:** `select(event, who, mode, cue)` as one verb every push channel calls; the mode detector over STM with its union fallback; 10.3's emitted dir as the one once-ledger; the delivery row widened to items; replaces the 4 packers and the per-channel `k` and section caps (one ladder from `hook_budget`) | feature (spec) | after 36.3 |
| 36.5 | **The agent-start pack (was I1.g; L616, L617, L619):** I1.g's spec amended in place ([[task-agent-start-context]], approved 2026-12-08): every subagent starts with its units, the split block (half scoped strength by 36.1's areas, half unscoped BM25; B 4 or 8 KB by meas-struct's pre-registered test) and the primer's top, built by the parent from files only, measured live in the flow report; leaves row 7 | feature (spec) | spec approved; RED (a RED agent) and GREEN after 36.1's merge, from 0.95.0 |
| 36.6 | **Always-on to target (absorbs I1.h):** prose `encoded-as` a unit leaves always-on text for its pointer line; `MEMORY.md` a view of the header; always-on bytes measured each release against ADR 0007's 17,849 B | change | after 36.3 |
| 36.7 | **The measures (with I1.i):** `rmx review context` reads the one ledger: delivery then use, misses by class per release, the asks per brief and per spec by kind (POP row ak's tally folded in); and, once 36.2 gives items an action field, the acted result per delivered lesson: did the agent make the call it asks for (L621) | feature (spec) | with 36.4 |

| 36.8 | **Edge attributes in the store (L569):** the bridge keeps a `rel:` edge's `{...}` attributes (GMD SPEC §5), which it parses and drops today, in the shape 36.0 decides; reads and set algebra can filter and rank on them; the facts log carries them; a parity check proves a rebuild from the files reproduces them (L570) | feature (spec) | after 36.0; before 36.2 |
| 36.9 | **Typed scopes: the topic list, the `code:` target, the recorder (ADR 0009 `#amend-scope`, L589):** `.claude/scope-topics.md` with its reader, lint and nodes; `[[code:<path>::<qualname>]]` resolved to the code entity under every verb (a qualname by its leaf and the def's line, ambiguous names counted); the one recorder that prints a whole `rel: scoped-to` line with `at` and the type's `fp` (code: the literal and the structural address, moved into the engine from row wh's `bug-site.py`); MEMORY-RULES edited at its merge | feature (spec) | after 36.1 and 36.8; before 36.2 |
| 36.10 | **Code files say what they implement (L588 Q345):** a compact `# rel:` block after the shebang, encoding and module docstring, before the first import, never line 1; ingest parses it from Python and shell comments; the GMD gate checks its targets and place; a stale `implements` dated by git blame takes `process:`'s drift flag | feature (spec) | after 36.9 |
{#tasks-table}

**Overlap with queued work (ctx-inv Q7):** I1.g moves here as 36.5; I1.h is absorbed by 36.6;
I1.i is sequenced with 36.7 and reads 36.4's ledger; 26.9 (the impression pattern layer) is
absorbed by 36.2 and 36.3; plan-34's G6, G7 and G3 are built in plan-34's slices and used by
36.3; plan-10's 10.3 is built as 36.4's once-ledger; POP row ak's tally becomes part of 36.7.
Each absorbed item's own row is closed with a pointer here when this plan is approved.
{#overlap}

**Order and releases.** No production code before a task's spec is approved. 36.0, the specs
of 36.1 and 36.5 (both approved), and 36.5's replays run now (read-only); builds go into releases from 0.95.0 on,
placed by the lead when the specs are approved, never into the pared 0.94.0 (L549). {#order}

## Measures and done {#measures}

- **Subagent reach:** 36.5's replay shows the scoped-lesson block reaching the priors of M7's
  and M8's subagent rows at a stated byte cost; after 36.4, the next releases' ch-bsd rows show
  the salience and retrieval misses on subagent rows falling (the `class` column).
- **Check-gap:** the share of registry rows with `Guard: prose-only` falls release over release
  as the ladder promotes lessons to units.
- **Always-on:** bytes per release toward 17,849 B.
- **Asks:** the asks per brief and per spec, by kind, fall as briefs and specs improve.
- **One of each:** one header, one scope vocabulary, one ladder, one select verb, one
  once-ledger, one delivery row; the 4 packers and the 5 taxonomies retired.

**Done when** 36.0-36.7 are merged and their measures are in a release report. {#done}

## Risks {#risks}

- **The backfill is large** (525 memory files, about 376 impression lessons, the spec lessons,
  16 PATTERN files, 619 registry rows): lessons first, memories later, each pass counted.
- **A wrong mode hides context:** the detector's union fallback, never a hidden rule, and 36.4
  measures it on recorded sessions first.
- **Salience has no delivery fix:** the evidence lever is promotion to a check (the T4 checks
  failed 126 of 1,309 commit runs); select's gists placed at the action are a bet 36.5 measures.
- **The curator writes to live stores:** the lead's writes only, announced and backed up.

{#risks-list}
