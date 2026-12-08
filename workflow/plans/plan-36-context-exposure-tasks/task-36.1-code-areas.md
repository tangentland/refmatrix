---
gmd: "0.1"
id: task-36.1-code-areas
title: "Task 36.1: named code areas: every tracked file in exactly one area, each area a concept in the graph, held by a lint, and a brief's named files mapped to areas"
tags: [task, plan-36, code-areas, scope, context, checks, verbs, graph]
metadata:
  node_type: task
  status: approved
  kind: feature
  pop_row: 36
  plan: plan-36-context-exposure
  created: 2026-12-07
  author: ch-architect (arch-360)
---

# Task 36.1: named code areas {#root}

> POP row 36 · kind: feature, its first build: RED and GREEN apart (L415) · decided by
> [[refmatrix/adr-0009-context-pool-and-selection#scope]] · read at `d29131ff`, rulings to L572;
> amended 2026-12-07 by arch-0009a for ADR 0009 `#amend-scope` (Proposed; rulings to L587): D4's
> SA-class row and D9's one node writer, nothing else ·
> subjects: `instructions` (the check unit and its builtin), `cli` (the verb), `store-daemon` (the
> membership derive in ingest), `lanes-tests` (the real-input tests) · shared code (ingest and the
> store): a ch-bsd pass at its merge (L559).

rel: implements -> [[plan-36-context-exposure#tasks]]
rel: specified-by -> [[refmatrix/adr-0009-context-pool-and-selection#scope]]
rel: specified-by -> [[refmatrix/adr-0009-context-pool-and-selection#amend-scope-tasks]]
rel: derives-from -> [[ledger-rulings#rulings]]
rel: derives-from -> [[agent-brief-arch-360#amendments]]
rel: depends-on -> [[refmatrix/adr-0007-instruction-architecture#t4-two-triggers]]
rel: depends-on -> [[refmatrix/adr-0007-instruction-architecture#layers]]
rel: depends-on -> [[refmatrix/adr-0006-module-layout-and-layering#names]]
rel: depends-on -> [[refmatrix/adr-0008-two-tier-verb-host#tier-field]]
rel: related-to -> [[exploration-impression-routes#part-b-list]]
rel: related-to -> [[exploration-registry-prior#forward-family]]
rel: related-to -> [[spec-lessons#subject-instructions]]

## Goal {#goal}

One place vocabulary for the context pool (Q325): every tracked file belongs to exactly one
named code area; every area is a concept in the store whose membership its globs define, so it
is queryable and walkable like any concept (L568, A1); a lint holds the placement at every commit
and over the whole tree; and the files a brief names, with those of the specs it names, map to
areas mechanically. 36.2 scopes items to these nodes and 36.4 and 36.5 key cues on them. An area
is the coarse grain of the `code:` typed scope (ADR 0009 `#amend-scope-typed`). This task builds
no item, no selection, no curator and no topic list (36.9's). {#goal-body}

## Evidence {#evidence}

Measured at `d29131ff` with a prototype of D2's matcher and the table in [[#starting-table]]
(scripts in the session scratchpad, not committed; GREEN rebuilds them as the code).
{#evidence-lead}

- **The table places the tree.** 13 areas place all 5,005 tracked files; 0 files in no area; 0
  files tied between two areas; 0 globs matching nothing (2 globs name this task's new files).
  Files per area: memory 70, stm 27, instructions 253, store-daemon 80, ingest 49, retrieval
  127, hub 30, verbs 97, lanes-tests 73, process 3,763, gmd-docs 85, eval 337,
  release-deploy 14. A naive match of every file against every glob takes 0.19 s.
- **Shared files.** Over the 263 briefs in `workflow/agents/`, 6 files are named by at least
  20%: `scripts/lane-local.sh` 35%, `CLAUDE.md` 30%, `workflow/bug_registry.md` 29%,
  `scripts/rmx-master` 25%, `scripts/lane-mini.sh` 24%, `workflow/ledgers/rulings.md` 24%. The
  next is `src/refmatrix/hooks.py` at 13%, a real code file.
- **Briefs discriminate.** With the 6 set aside, a brief alone names a median of 2 areas besides
  `process` (mean 1.9, max 7; 34 briefs name none). With D6's one hop into the 269 task specs the
  briefs name: median 3, mean 4.0, max 12, 13 with none. Share of briefs naming each area (no
  hop): process 90%, instructions 38%, gmd-docs 29%, verbs 27%, retrieval 24%, memory 19%,
  store-daemon 14%, stm 13%, lanes-tests 9%, eval, release-deploy, hub and ingest 5% each.
- **Re-measured at `76dc9e43`** with the hub files added to `shared` and plans in the hop (263
  briefs; 196 spec hops and 63 plan or top-level task hops): areas besides `process`, median 3,
  mean 3.9, max 12, 12 with none (spec hop only: 13 with none). The hub files fall in `process`,
  so dropping them changes no other area; the plan hop adds little. Code modules named per cue
  (the `modules` glob, `src/**/*.py`): median 2, mean 4.6, 66 cues with none, which is where the
  glob leg alone has to carry the cue.
- **Two real briefs.** `fix-cc.md` (it names no spec): instructions (`checks.py`,
  `instructions.py`, `tests/test_instruction_checks.py`, `tests/test_instruction_dispatch.py`),
  verbs (`verbs.py`, `verbs_host.py`), gmd-docs (`scripts/lint-gmd.sh`, `tools/gmd/lint.py`),
  process (one measurement); shared dropped: the two lane scripts. `arch-360.md` at `d29131ff`:
  alone process 5, memory 3, gmd-docs 2, instructions 1; with the hop into
  `task-agent-start-context.md`, instructions 8, process 6, gmd-docs 3, memory 3.

## D1. The table {#d1-table}

`.claude/code-areas.md`, a project-local GMD file: the reader, matcher, lint, membership derive
and verb are packaged; the table is the project's own and never shipped (ADR 0007
[[refmatrix/adr-0007-instruction-architecture#layers]]). {#d1-lead}

- **Frontmatter** carries the usual GMD keys plus one block, `code-areas:`, with exactly these
  keys: `version` (must be `1`), `shared` (a list of globs, [[#d6-brief]]), `briefs` (one glob:
  the project's brief files, for the `shared` measure), `specs` (a list of globs: the task specs
  and plans D6's hop follows), `modules` (one glob: the code modules, D6's module grain),
  `aliases` (a map from an old area id, or a spec-lesson subject, to a current area id). Any other key in the block is a table error naming it, so a typo never disables a
  rule silently. 36.3 adds `budget` and extends the reader then.
- **Body:** an H1 `{#root}`; then one `## <title> {#<area-id>}` per area (the shape
  `memory_index._CLASS_HEAD_RE` reads, one reading rule); then prose (the description, skipped)
  and list items. A list item holds only backticked globs separated by spaces. A list item with
  any other text is a table error naming the line: a glob is never dropped because a line held
  prose. `rel:` lines are skipped.
- **Area ids:** `[a-z0-9][a-z0-9-]*`, unique. An alias names a current id and is never itself an
  id. Area ids are stable addresses (ADR 0009 `#scope-ids`). An area's node is the anchor
  `code-areas#<id>`.
- **In the GMD gate:** `scripts/lint-gmd.sh` adds `.claude/code-areas.md` to its scope, as it
  holds `.claude/PROJECT_PROFILE.md`, so `[[code-areas#<id>]]` resolves for 36.2's `scoped-to`
  edges.
- **Starting content:** [[#starting-table]], verbatim, re-checked at GREEN's base: a file tracked
  since `d29131ff` that no glob places gets a glob (GREEN's judgment, named in the summary).

## D2. Matching {#d2-match}

- **Paths** are repo-relative POSIX paths of tracked files.
- **The glob dialect** (one dialect, stated): `**` as a whole segment matches any run of
  segments, including none (`a/**`, `**/b`, `a/**/b`); `*` matches any run of characters
  within one segment; `?` one character other than `/`; every other character is literal. A
  glob with `[`, `]`, `{`, `}`, a leading `/` or `!`, a `..` or `.` segment, a trailing `/`, or a
  `**` inside a segment (`a**`) is a table error naming it.
- **The most specific glob wins.** A glob's specificity is the length of its text before its
  first `*` or `?` (its whole length when it has none). A file's area is the area of its most
  specific matching glob. Two areas whose best globs for one file are equally specific is a
  **tie**, a finding on that file ([[#d5-lint]]); two globs of one area never tie.
- **No match** is `None`, never a default area. `of` then suggests the areas of the file's
  tracked siblings in its directory, most common first.

## D3. The areas {#d3-areas}

Thirteen areas, from the `src/refmatrix/` modules and the six spec-lesson subjects
([[#merge]]). The full globs are [[#starting-table]]. {#d3-lead}

| id | title | the `src/refmatrix/` modules it holds |
|---|---|---|
| `memory` | Memory | `memory_index`, `memory_layout`, `ingest_gmd` (the bridge), `handoff`, `promote`, `supersede`, `consolidate`, `brief` (memory briefs), `taxonomy`, `gmd_curator`; `cli/memory_cmds`, `cli/state_cmds` |
| `stm` | STM, focus and sessions | `stm`, `stm_capture`, `composite`, `use_observations`, `session_ingest`, `session_launchctl`, `cctree`; `cli/focus_cmds`, `cli/session_cmds` |
| `instructions` | Instructions and context delivery | `instructions`, `hooks`, `search_hooks`, `hook_budget`, `hook_reports`, `hook_writes`, `compose`, `practices`, `stacks`, `init_agents`, `upgrade`, `checks`, `agent_limits`, `agent_ledger`, `shell_calls`, `switches`, `code_areas` (new), the plan-36 `pool` family (36.2 on); `templates/**`; `cli/admin_cmds`; `.claude/` instruction artifacts |
| `store-daemon` | Store and daemon | `store`, `daemon`, `duckdb_catalog`, `backend`, `vectors`, `replica_merge`, `partitions`, `launchctl`, `scheduler`, `subproc`, `jsonl_ledger`, `discovery`, `workdir`, `watch`, `fingerprint`, `edge_records`, `ingest_records`; `cli/daemon_cmds`, `cli/catalog_cmds`, `cli/vectors_cmds`, `cli/removal_cmds` |
| `ingest` | Ingest and sync | `ingest`, `sync`, `enrich`, `identifier`, `coref`, `terms`, `learn_queue`, `learn_switch`; `cli/ingest_cmds`, `cli/learn_cmds` |
| `retrieval` | Retrieval | `search`, `query`, `recall`, `recall_pack`, `context`, `scan`, `pagerank`, `ppr`, `assoc`, `reinforcement`, `primer`, `graphread`, `kwic`, `helix`, `telemetry`; `cli/query_cmds`, `cli/search_cmds`, `cli/scan_cmds`, `cli/grep_cmds`, `cli/graph_cmds`; `bin/` |
| `hub` | Hub and models | `hub`, `bus`, `modelsrv`, `models_local`, `embed_worker`, `embedder`, `reranker`, `net`, `ui/`; `cli/hub_cmds` |
| `verbs` | Verbs, CLI core, MCP and the mod | `verbs`, `verbs_host`, `httpsock`, `mcp`, `modctl`, `modgen`, `caller`, `envknob`; `cli/__init__`, `cli/__main__`, `cli/verb_cmds`, `cli/mod_cmds`; `mod/` |
| `lanes-tests` | Lanes and test infrastructure | none: shared test fixtures, the sandbox, timing, the lane and nightly scripts |
| `process` | Process | none: `workflow/`, the process scripts |
| `gmd-docs` | GMD and docs | none: `docs/`, `tools/gmd/`, the GMD gate |
| `eval` | Evals | none: `eval/` |
| `release-deploy` | Release and deploy | `__init__` (the version); packaging, the deploy and backup scripts |

{#d3-table}

Tests go to the area of the feature they test (`tests/test_<feature>*.py` globs); fixtures
shared across features go to `lanes-tests`. After 29.5's `tests/<module>/` layout, a test
directory's glob replaces its name globs.

## D4. The merge table {#merge}

What each older label becomes. 36.2's backfill reads it; nothing in 36.1 rewrites a label. The
registry's Family is not merged: it stays, unchanged, as the mechanism facet, read as a
`mechanism:` typed scope (ADR 0009 `#amend-scope-typed`), and a row's area comes from its own
`File(s)` (L572). {#merge-lead}

| older label | becomes |
|---|---|
| spec-lesson subject `memory`, `instructions`, `store-daemon`, `lanes-tests`, `retrieval` | the area of the same id |
| spec-lesson subject `cli` | `verbs` (`aliases: {cli: verbs}` while `spec-lessons.md` keeps `#subject-cli`) |
| impression class `SA-n`, `other:<label>` | `SA-n`: a `mechanism:` typed scope, `[[self-audit#q-*]]` (`SA-1` is `#q-real`, ... `SA-10` `#q-power`); `other:<label>`: the `other:` type with that label (ADR 0009 `#amend-scope-typed`) |
| feedback class `process` (Kinds of work) | areas `process`; modes `orchestrating` |
| feedback class `review` | modes `reviewing`, `orchestrating` |
| feedback class `ledgers` | areas `process`; modes `orchestrating` |
| feedback class `agents` | modes `orchestrating` |
| feedback class `clones` | areas `process`; modes `orchestrating`, `building` |
| feedback class `deploy` | areas `release-deploy`, `store-daemon`; modes `releasing`, `debugging` |
| feedback class `services` | areas `store-daemon`, `hub`; modes `releasing`, `debugging` |
| feedback class `tests` | areas `lanes-tests`; modes `building`, `reviewing` |
| feedback class `evidence` | general (no area); all modes |
| feedback class `design` | general; modes `building`, `reviewing`, `specifying` |
| feedback class `session` | areas `memory`, `stm`; modes `orchestrating` |
| feedback class `injection` | areas `instructions`, `retrieval` |

{#merge-table}

Each `areas` / `modes` entry becomes a `scoped-to` edge in 36.2 (ADR 0009 `#pool-edges`). Two
label sets stay: the census ids (ADR 0007's claim ledger) and the compiled subjects (ADR 0002's
topics). Neither is a scope (ADR 0009 `#scope-replaces`).

## D5. The lint {#d5-lint}

One judge, `code_areas.check(repo, *, files=None, at=None)`, used by the verb and by the check
builtin. {#d5-lead}

- **Findings:** `table` (the table cannot be read; its line and reason), `unplaced <path>`,
  `tied <path>: <area> (<glob>) = <area> (<glob>)`, and in full mode `dead glob <area>: <glob>`
  and `dead shared <glob>` (a glob that places no tracked file: a stale line).
- **Full mode** (`files=None`): every tracked file (`git ls-files`, or `git ls-tree -r
  --name-only <at>` for a commit).
- **Files mode:** only the given files that exist at `at` (a deleted path is skipped); no tree
  listing.
- **The `code-areas` check unit** (local to this project, `.claude/checks/code-areas.md`, on
  `commit` and `merge`, bound as `registry-row` is, `run: 'rmx rules builtin code-areas'`) calls
  the builtin `code-areas` in `checks.BUILTINS`. The builtin reads the table **at the judged
  commit** (`_Env.new`), judges `RMX_CHECK_FILES` in files mode, and switches to full mode at
  that commit when the table itself is among the files (an edit can unplace any file). A commit
  that removes the table fails, naming the removal; a project that never had one passes, with
  `registry-row`'s no-file skip. A table error is a check failure naming the line, not `could
  not run`. Its message, at most 1,000 B: the first 5 findings, `+N more`, and the fix (`add a
  glob under its area in .claude/code-areas.md; rmx areas of <path> suggests one`).
- **The pattern is an existing one:** `fixed-is-reachable` is a local unit calling a packaged
  builtin. The unit is promoted to the template when a second project keeps a table (ADR 0007
  `#layers`).

## D6. A brief's named files {#d6-brief}

`code_areas.brief_areas(text, repo)` (a new module: `brief.py` is the memory-brief detector,
plan-36 36.1): the areas of the files a brief names, with those of the specs it names, for 36.5's
cue and for any agent that asks. It gives the cue two grains: the named areas, and the **code
modules** the texts name, which start select's graph walk (ADR 0009 `#select`, at module grain:
rep-365 found module grain reaches a little more than the areas alone,
[[plan36-replay-2026-12-07#for-the-spec-list]] item 3). {#d6-lead}

1. **The texts:** `text` (an Agent prompt, or a brief file's text), and the brief file the text
   names: the first `workflow/agents/<x>.md` path (`agent_ledger._BRIEF_RE`, the rule the launch
   ledger already uses), read from the path as written (a littlebig clone path is read from the
   clone) or against the repo when relative.
2. **One hop to the specs and plans** (the lead's answer to rep-365): every named file matching
   one of the table's `specs` globs is read at the repo's current commit (its working tree), and
   its named files join the brief's. The hop is not followed again from a spec or plan. Most
   builder briefs name only the spec and hub files, while the spec names the `src` files.
3. **Named files:** each path-like token, cleaned: wrapping backticks, quotes and brackets;
   trailing `.,;:)`; a `:N` or `:N-M` line suffix; a `#anchor`. An absolute path under the repo's
   top becomes repo-relative; an absolute path `/Volumes/littlebig/<dir>/<rest>` becomes
   `<rest>` when `<rest>` is tracked (a clone of this repo); `~/` is expanded first. A bare
   basename becomes the one tracked file of that name; with two or more it is `ambiguous`. A
   token that is not a tracked file after cleaning is skipped and not counted (prose). A glob
   token (`tests/test_x*.py`) is skipped and counted. The brief file itself is not a named file;
   a spec it hops to is (it is in `process`).
4. **Shared files give no area** (the table's `shared` globs): they are dropped and listed. They
   are the files the measure finds in at least 20% of briefs, and the hub files the lead names
   (plan-of-plans, `handoff.md`, the registry, `CLAUDE.md`, `PROJECT_PROFILE`, ORCHESTRATION,
   operating-rules, the rulings, OPEN, CLOSED, SELF_AUDIT). The brief file itself is never a
   named file.
5. **Modules:** every named file matching the `modules` glob, and every module reference
   `<stem>.<Name>` (`daemon.OPS`, `verbs.VERBS`) whose `<stem>` is the stem of exactly one module
   (two or more: `ambiguous`).
6. **Result:** `areas` (each area with its files and whether each came from the brief or a spec,
   by file count, then id), `modules` (each with its area and where it came from), `specs` (the
   specs and plans read), `shared` (each with where it came from: the brief, or the spec or plan
   it hopped to), `ambiguous`, `globs`, `unread` (a brief or spec that could not
   be read, with the reason). No store, no daemon.

**The `shared` measure:** `code_areas.shared_measure(repo, threshold=0.2)` lists every tracked
file named by at least `threshold` of the files matching the table's `briefs` glob, with its
count, its share and whether the table lists it. "Named by a brief" is D6 steps 1 and 3 on the
brief's own text: no hop, and shared files counted (they are what it measures). The lead refreshes `shared` from it; nothing rewrites the
table. {#d6-shared}

## D7. The verb {#d7-verb}

`rmx_areas`, a read verb of the store tier (ADR 0008 [[refmatrix/adr-0008-two-tier-verb-host#tier-field]]),
in `verbs.VERBS` with its CLI twin and its generated MCP tool. It reads the repo only: no store
open, no daemon call. `repo` defaults to the store's project directory, as `rmx_rules_check`'s
does. {#d7-lead}

| action | arguments | returns | CLI |
|---|---|---|---|
| `of` | `paths` | per path: `area`, the winning `glob`, `tied` (areas), `suggest` (areas, for no match) | `rmx areas of <path>... [--json]` |
| `brief` | `text`, or `paths` (one or more brief files) | D6's result, one per path | `rmx areas brief <file>...\|- [--json]` |
| `check` | `files` (optional), `at` (optional commit) | `ok`, `mode`, `judged`, `findings` | `rmx areas check [--at <sha>] [<file>...] [--json]`: exit 1 on any finding, 2 on a table error |
| `shared` | `threshold` (default 0.2) | D6's measure | `rmx areas shared [--threshold 0.2] [--json]` |

{#d7-table}

The CLI group sits in `cli/admin_cmds.py` beside `rules` (444 lines), or in a new member
`cli/areas_cmds.py` by ADR 0006 `#names`: GREEN's choice, named in the summary.

## D8. Loud, never silent {#d8-loud}

- A table that cannot be read is a `table` finding naming the file, line and reason: the verb
  raises `VerbError`, the CLI exits 2, the check fails, the derive (D9) links nothing and says
  so. Nothing is judged as clean by a table that was not read.
- `git` that cannot list the tree raises `VerbError` naming the command; the builtin fails
  `could not run` with it.
- In `brief`, an unreadable brief or spec is in `unread` with its reason, and the CLI prints it.
- No `except: pass`, no default area, no skipped list item, no uncounted file in the derive.

## D9. Areas in the graph {#d9-graph}

Each area is a concept whose membership its globs define (A1, L568). The store's copy is derived
from the files (the table and the tracked files), so a rebuild reproduces it (L570).
{#d9-lead}

- **The node** of area `<id>` is the entity of kind `concept` named `code-areas#<id>`: the name
  and kind `ingest_gmd` gives an anchored node (`_entity_name(doc_id, anchor)` is
  `<doc id>#<anchor>`, upserted as `kind="concept"`), with the table's frontmatter id
  `code-areas`. An anchored wikilink resolves concept first (`_resolve_target_eid`), so
  `[[code-areas#<id>]]` resolves to it.
- **The derive creates it.** `.claude/` is outside the corpus roots (`src docs workflow tests
  eval`), so no doc ingest ever reads the table; the in-area derive is the one writer of area
  nodes. It upserts one node per area (its title in meta) before it writes any link, then
  resolves the pending refs whose target names an area node (`resolve_pending_refs` with those
  names). So 36.2's `rel: scoped-to -> [[code-areas#<id>]]` lands on the node whether its file
  is ingested before the derive (a pending ref, resolved here) or after (resolved at once).
- **One writer of vocabulary nodes.** The node upsert and its pending-ref resolution is one
  function taking a vocabulary file's id and its node ids; 36.9's topic list
  (`.claude/scope-topics.md`, ADR 0009 `#amend-scope-list`) calls it, so no second node writer
  appears. 36.1 tests it through the area table (R13); 36.9's spec names its own test.
- **Aliases and removed areas are 36.2's.** No store node is made for an alias: 36.2's parser
  maps an alias id to its area id before it writes the edge (the table's `aliases`), so no edge
  pends on an alias. An area removed from the table loses its node and links at the re-derive,
  and an edge still naming it dangles like any removed anchor's; 36.2's lint names an edge to an
  area id the table lacks.
- **The linkage** `in-area`: every `doc` and `code` entity whose `path` is a tracked file of the
  project is linked to its file's area node, so the cell `(in-area, code-areas#<id>)` is the
  bitmap of the area's entities. Memories, concepts and entities with no tracked path get none.
- **When:** at ingest, in the pass that writes a file's entities (one link per entity, written
  with them, through the daemon's ops: one writer); and, when the table's content sha differs
  from the one recorded in `derive_stamps`, a full re-derive (clear every `in-area` link, link
  every tracked file's entities again) in bounded batches, like the other derive passes.
- **Counted:** each ingest report and the re-derive say `in-area: N entities in M areas, K
  unplaced files`; an unplaced file gets no link and is named in the count's sample.
- **The facts log** carries the links, as every link, so log replay restores them.
- **Queryable:** `rmx query "in-area:code-areas#memory"` returns the area's entities; `rmx
  neighbors code-areas#memory` walks to them.
- **Where it runs:** ingest (`ingest.py`, the derive stamp machinery in `store.py`), not
  `code_areas`: the engine module stays store-free, and ingest calls its matcher.

## Acceptance criteria {#acceptance}

Each names its test ([[#red]]). Tests use the dev `rmx` (`tests/devbin.py`) in throwaway git
repos under a short `mkdtemp()` root; D9's run on a sandbox daemon on a throwaway store
(CLAUDE.md `#test-discipline` rule 4); the repo guards read this checkout read-only.
{#acceptance-lead}

- **AC-1 The tree is placed.** `rmx areas check --json` on this checkout: `ok`, no finding, and
  `judged` equals the count of `git ls-files`. R1.
- **AC-2 The most specific glob wins; `*` stays in its segment; `**` crosses; no match gives
  suggestions.** R2.
- **AC-3 A tie is named** by `check` (file and both globs) and by `of` (`tied`). R3.
- **AC-4 Every table error is named with its line** and judges nothing. R4.
- **AC-5 The full check names unplaced files, dead globs and dead shared globs;** an untracked
  file is not judged. R5.
- **AC-6 The commit and merge check,** through the generated hook (`rmx rules check`): an added
  unplaced file fails; a placed one passes; an unplaced file outside the commit passes (files
  mode lists no tree); a table edit that unplaces another file fails (full mode at the commit);
  removing the table fails; a project with no table passes; a merge range adding an unplaced
  file fails. R6.
- **AC-7 A brief maps to areas:** the fixture copy of `fix-cc.md` at `d29131ff` gives
  `instructions`, `verbs`, `gmd-docs`, `process` with the files in [[#evidence]], and `shared`
  holding the two lane scripts; a brief naming a spec or a plan adds its files, marked as from
  it, and does not follow a spec's own spec; a brief naming only hub files and a spec gets its
  areas from the spec alone, the hub files listed in `shared`; `modules` holds the named
  `src` files and a `daemon.OPS`-style reference's module; the clone-path brief, `file:line`,
  `#anchor`, a bare unique basename and an ambiguous basename each resolve as D6 says. R7.
- **AC-8 An unreadable brief or spec is said,** never dropped. R8.
- **AC-9 The shared measure:** on a planted briefs dir, a file named by 3 of 10 briefs is listed
  at 0.3 with `in_table`. On this checkout the measure agrees with an independent count over the
  same briefs: the test runs `rmx areas brief` once over all the brief files and counts, per file, the
  briefs that name it from their own text (source `brief`, in an area or in `shared`); every
  file whose count reaches the threshold is listed with that count and share, and no other file
  is. It names no file and no share, so briefs added later cannot turn it red (the shares move:
  `CLAUDE.md` 30% and the registry 29% at `d29131ff`, against 0.2). R9.
- **AC-10 The verb's surfaces:** CLI, MCP tool and verb are one set (verb parity), and the verb
  works in a repo with no `.refmatrix/`. R10, R11.
- **AC-11 The local unit's fixtures fire and pass.** R12.
- **AC-12 Areas are concepts:** after `rmx ingest` of a planted repo on a throwaway store, `rmx
  query "in-area:code-areas#<id>"` returns exactly the entities of that area's files; the ingest
  report counts placed and unplaced; a corpus doc's `rel: scoped-to -> [[code-areas#<id>]]`
  lands on the area node the derive made, both when the doc is ingested in the same run and in a
  later one, with no unresolved ref left; an edit of the table that moves a file to another area,
  then an ingest, moves its entities' links and records the new table sha; a table that cannot
  be read links nothing and is said. R13, R14.

## RED tests {#red}

RED writes these; each fails at `d29131ff` for the reason in its last column.
`tests/test_code_areas.py` is the feature's one new file (CLAUDE.md `#test-discipline` rule 2);
the rest extend existing files. Real inputs: R1 and R9 read this checkout; R7 reads a verbatim
copy of a real brief ([[spec-lessons#t-real-input]]). {#red-lead}

| # | test (file) | entry point | asserts | E at `d29131ff` |
|---|---|---|---|---|
| R1 | `test_every_tracked_file_has_one_area` (`tests/test_code_areas.py`, `repo_guard`) | `rmx areas check --json` in this checkout | exit 0; `ok`; `judged` = `git ls-files` count | `No such command 'areas'` |
| R2 | `test_area_of_takes_the_most_specific_glob` [literal over wildcard; `tests/test_memory_tags_taxonomy.py` → `ingest` over `tests/test_memory*.py` → `memory`; `**` at 0, 1 and 3 segments; `src/*.py` not matching `src/a/b.py`; no match → `suggest` from siblings] (same file) | `rmx areas of <paths> --json` on a planted table | each path's `area` and `glob` | `No such command 'areas'` |
| R3 | `test_a_tie_between_two_areas_is_named` (same) | `rmx areas check`; `rmx areas of` | exit 1, line names the file and both globs; `of` gives `tied` with both areas | `No such command 'areas'` |
| R4 | `test_table_errors_are_named_with_their_line` [duplicate id; list item with prose; `{a,b}`; `/abs`; `a**`; `../x`; unknown `code-areas` key; alias to a missing id; alias equal to an id; no area section; unreadable file; frontmatter not closed] (same) | `rmx areas check` | exit 2; stderr names the file, the line and the reason; no `ok` | `No such command 'areas'` |
| R5 | `test_full_check_names_unplaced_and_dead_globs` [unplaced tracked file; glob placing nothing; shared glob placing nothing; an untracked file in no area] (same) | `rmx areas check --json` | exit 1 with the three findings; the untracked file named nowhere | `No such command 'areas'` |
| R6 | `test_builtin` cases `code-areas/commit-adds-unplaced-file` (fails), `.../commit-adds-placed-file`, `.../unplaced-file-outside-the-commit`, `.../commit-edits-table-unplacing-another-file` (fails), `.../commit-removes-table` (fails), `.../no-table-in-project` (in `_NO_FILE`), `.../merge-range-adds-unplaced-file` (fails) (`tests/test_instruction_checks.py`, `_AC7`) | the generated hook, through `rmx rules check`, with `_copy_local_check(proj, "code-areas")` | the failing cases fail naming the file and the fix; the others pass | `AC-7: this checkout has no local check .claude/checks/code-areas.md` |
| R7 | `test_brief_maps_named_files_to_areas` [the `fix-cc.md` copy; a prompt naming a `/Volumes/littlebig/<clone>/workflow/agents/<x>.md` brief (a planted clone dir); a brief naming a spec that names a file and another spec; a brief naming a plan; a brief naming only hub files and one spec; `daemon.OPS` and an ambiguous `<stem>.<Name>`; `path:12-40`; `path#anchor`; `hook_budget.py`; an ambiguous basename; a glob token; only shared files] (`tests/test_code_areas.py`, fixtures `tests/fixtures/code_areas/`) | `rmx areas brief <file> --json` and `-` on stdin | areas and files as AC-7 (the spec's files marked `spec`; the second spec's files absent); `shared`, `ambiguous`, `globs` as planted; the brief file in no area | `No such command 'areas'` |
| R8 | `test_brief_names_an_unreadable_brief_or_spec` (same) | `rmx areas brief -` naming a brief and a spec that do not exist | exit 0; `unread` holds both paths and reasons; the CLI prints them | `No such command 'areas'` |
| R9 | `test_shared_measure` [planted 10 briefs, 3 naming X; this checkout] (same; the checkout case `repo_guard`) | `rmx areas shared --json` | X at 0.3, `in_table` as planted; on this checkout the listed set, counts and shares equal the test's own count from one `rmx areas brief <every brief> --json` call's per-brief results (source `brief`), at the same threshold | `No such command 'areas'` |
| R10 | the existing parity tests over `rmx_areas` (`tests/test_verb_parity.py`: a twin row and its `_TWIN_SETUP` if it needs a repo) | the verb, its CLI twin and its MCP tool | one set; schemas generated; the twin calls the verb | the verb is not in `VERBS` (each parity test names it) |
| R11 | `test_areas_needs_no_store` (`tests/test_code_areas.py`) | `rmx areas check` in a repo with no `.refmatrix/`, under a sandbox `HOME` | exit 0 on a placed tree; no `.refmatrix/` created | `No such command 'areas'` |
| R12 | `test_this_checkouts_local_units[code-areas]` (`tests/test_instruction_units.py`, existing, parametrized over the checkout's local units) | the unit's fixtures through the runner and the generated command | `fire` envelopes fire, `pass` envelopes pass | no case (the unit does not exist) |
| R13 | `test_ingest_links_every_file_entity_to_its_area` [two areas, a code and a doc file in each, one unplaced file; a `docs/` doc with `rel: scoped-to -> [[code-areas#a]]` in the first ingest, and a second such doc added before a second ingest] (`tests/test_code_areas.py`, the sandbox daemon fixture) | `rmx ingest` on a throwaway store, then `rmx query "in-area:code-areas#<id>"` and `rmx neighbors code-areas#a` | each area returns exactly its files' entities; the report says `in-area: ... 1 unplaced`; the unplaced file's entities have no link; both docs reach `code-areas#a` over `scoped-to` and the ingest reports no pending ref left for it | `in-area` returns nothing (no such linkage) |
| R14 | `test_a_table_change_rederives_membership` [move a glob from one area to another; an unreadable table] (same) | edit the table, `rmx ingest` again, `rmx query` | the file's entities move; the stamp holds the new sha; an unreadable table: no link changes and the ingest says why | `in-area` returns nothing |

{#red-table}

**Mutants GREEN kills:** specificity reversed or by glob length (R2); `*` crossing `/` (R2); a
tie resolved by table order (R3); a prose list item skipped (R4); an unknown frontmatter key
ignored (R4); dead globs not reported (R5); the commit mode listing the tree (R6,
outside-the-commit); the table edit not switching to full mode (R6); a removed table passing
(R6); shared files kept (R7); the spec hop followed twice, or not at all (R7); an ambiguous
basename resolved to its first match (R7); an unreadable brief dropped (R8); the derive skipping
code entities, or linking memories (R13); the re-derive keyed on mtime instead of the table's sha
(R14); an unreadable table clearing every link (R14). {#mutants}

## Files {#files}

- `src/refmatrix/code_areas.py` (new, engine layer: imports neither `cli` nor `verbs`, ADR 0006
  L1, L2; opens no store): the table reader, D2's matcher, `check`, `brief_areas`,
  `shared_measure`.
- `src/refmatrix/ingest.py` and `src/refmatrix/store.py` (the derive stamp): D9.
- `src/refmatrix/checks.py`: the `code-areas` builtin in `BUILTINS`.
- `src/refmatrix/verbs.py`: `rmx_areas`.
- `src/refmatrix/cli/admin_cmds.py` or a new `cli/areas_cmds.py` (D7).
- `.claude/code-areas.md` (new, [[#starting-table]]) and `.claude/checks/code-areas.md` (new).
- `scripts/lint-gmd.sh`: `.claude/code-areas.md` in the gate's scope (D1); its `gate-file` lines
  if it reads a new file.
- Tests: `tests/test_code_areas.py` (new), `tests/fixtures/code_areas/` (new),
  `tests/test_instruction_checks.py`, `tests/test_verb_parity.py`; `tests/test_instruction_units.py`
  unchanged (it picks the unit up).
- Generated docs: if `tests/test_docs_generated.py` holds the CLI tree, GREEN regenerates it
  (`scripts/gen-cli-tree.py`).

{#files-body}

## Risks (self-audit) {#risks}

- **SA-1 real:** R1 and R9 run the verb on this checkout's real tree and briefs; GREEN's summary
  pastes `rmx areas check` on its base, `rmx areas brief workflow/agents/fix-cc.md`, and an
  ingest of a copy of this repo into a throwaway store with `rmx query "in-area:code-areas#memory"`
  (count against `rmx areas check`'s memory count).
- **SA-2 wiring:** every case goes through the CLI, the generated hook or `rmx ingest`; R12 runs
  the unit's own fixtures through the generated command.
- **SA-3 census:** the builtin's siblings in `BUILTINS` and the parity tables
  (`test_verb_parity.py`'s twin and wiring-class tables) each get their row; every ingest path
  that writes a file's entities (the file ingest, the GMD bridge for repo docs, sync, reingest)
  writes `in-area` or is named as not needing it; every deleter of a file's entities removes its
  links (a purge must not leave `in-area` rows behind).
- **SA-4 bound:** files mode makes one `git show` of the table; full mode one tree listing
  (0.19 s measured over 5,005 files with a naive match). Every git call goes through `checks`'
  bounded git helper; the check runs side by side with the others under the dispatcher's budget
  (bug-631, L555: measured, never cut). The re-derive runs in bounded batches, cooperative like
  the other derive passes, never one transaction over the store.
- **SA-5 busy vs down:** the verb and the check call no daemon (R11); the derive runs inside
  ingest's daemon ops, so a busy daemon delays it like any ingest and loses nothing.
- **SA-6 the guard can fire:** R6 plants an unplaced file in a real commit; R1 fails on the real
  tree at the next unplaced file; R4 plants each table error; R13 plants an unplaced file.
- **SA-7 loud:** D8; R4, R8, R13, R14.
- **SA-8 handoff:** items' `scoped-to` edges and the merge table's application are 36.2's; the
  edge attributes and inverse cells are 36.8's; the brief cue's use is 36.5's; the budget keys are
  36.3's ([[plan-36-context-exposure#tasks]]); the topic list, the `code:` symbol target, the
  fingerprints and the other typed scopes are 36.9's, 36.2's and 36.3's
  ([[refmatrix/adr-0009-context-pool-and-selection#amend-scope-tasks]]). Nothing else is deferred.
- **SA-9 the number:** `judged` is compared with an independent `git ls-files` count (R1), and
  the derive's per-area entity count with the files `rmx areas check` places (SA-1).
- **SA-10 test power:** every RED test's E line is a missing command, unit or linkage, so GREEN
  must build the surface; R6's passing cases each pair with a failing one in the same state.
- **The deploy window.** The local unit names `rmx rules builtin code-areas`. Between this task's
  merge and the deploy that carries the builtin, the dev tree's commit checks report it `could
  not run`, and CF2's runtime leg names the miss once it is built. The release that carries the
  builtin closes it, as for `fixed-is-reachable`.
- **New files outside every glob.** Each new tracked file under a new name pattern is named at
  commit in a clone (context, ADR 0007 `#amend-8`) and held at the merge in the dev tree. The fix
  is one line in the table; test name globs by feature prefix keep it rare.
- **The live store's first re-derive** links about every doc and code entity once. It runs at the
  first ingest after the deploy, through the daemon, in batches; the lead announces it and backs
  up first (CLAUDE.md `#permissions`).
- **Spec lessons applied** ([[spec-lessons#general]], `#subject-instructions`,
  `#subject-cli`, `#subject-store-daemon`, `#subject-lanes-tests`): `g-level` (this is the plan's
  feature, not one finding); `i-stale-by-another-task`: fix-cc's group (bug-630, 631, 636-641)
  edits `checks.py` and `tests/test_instruction_checks.py`, green-0931's units-compile check and
  bug-650's leg add commit checks, and 36.8 edits the bridge's link writes: GREEN starts from
  master after they merge, fetches before `merge-master.sh` (bug-402), and re-reads `_AC7`,
  `BUILTINS` and the link writers there; `i-decision-against-risks`: checked, D5's files mode
  against SA-4, the deploy window against D5's unit, D9's batches against SA-4;
  `t-real-input`: R1, R7, R9.

## Questions {#questions}

None open. Asked of the lead (L562) and answered: the brief mapping lives in a new `code_areas`
module and follows one hop to the specs a brief names (plan-36 36.1, as amended); the registry's
Family stays as the mechanism facet (L572); areas are concepts in the graph (A1, L568).
{#questions-lead}

## Appendix A: the starting table {#starting-table}

`.claude/code-areas.md` as GREEN writes it (D1), the table the evidence measured. {#starting-table-lead}

````markdown
---
gmd: "0.1"
id: code-areas
title: "Code areas: the one place vocabulary of the context pool (ADR 0009 #scope)"
tags: [code-areas, scope, plan-36]
code-areas:
  version: 1
  briefs: "workflow/agents/*.md"
  specs: ["workflow/**/task-*.md", "workflow/plans/*.md", "workflow/finished/plans/*.md"]
  modules: "src/**/*.py"
  shared: [CLAUDE.md, workflow/bug_registry.md, workflow/ledgers/rulings.md,
           scripts/lane-local.sh, scripts/lane-mini.sh, scripts/rmx-master,
           workflow/plan-of-plans.md, handoff.md, .claude/PROJECT_PROFILE.md,
           workflow/ORCHESTRATION.md, workflow/agents/operating-rules.md,
           workflow/bullshit/OPEN.md, workflow/bullshit/CLOSED.md, workflow/SELF_AUDIT.md]
  aliases: {cli: verbs}
---

# Code areas {#root}

Every tracked file belongs to exactly one area; the most specific glob wins. Each area is a
concept in the store: its files' entities are linked to it (`in-area`). `rmx areas check` judges
the whole tree, and the `code-areas` check judges each commit. A new file outside every glob:
add it under its area here.

rel: implements -> [[refmatrix/adr-0009-context-pool-and-selection#scope]]

## Memory {#memory}

The curated memory dir and its bridge, the index, save-state and recall-state, compile, supersede, memory briefs.

- `src/refmatrix/memory_index.py` `src/refmatrix/memory_layout.py` `src/refmatrix/ingest_gmd.py`
- `src/refmatrix/handoff.py` `src/refmatrix/promote.py` `src/refmatrix/supersede.py`
- `src/refmatrix/consolidate.py` `src/refmatrix/brief.py` `src/refmatrix/taxonomy.py`
- `src/refmatrix/gmd_curator.py`
- `src/refmatrix/cli/memory_cmds.py` `src/refmatrix/cli/state_cmds.py`
- `tests/test_memory*.py` `tests/test_save_state*.py` `tests/test_savestate*.py`
- `tests/test_brief_*.py` `tests/test_handoff*.py` `tests/test_compaction_handoff.py`
- `tests/test_global_memory.py` `tests/test_subject.py` `tests/test_bridge_*.py`
- `tests/test_body_precedence.py` `tests/test_ingest_gmd*.py` `tests/memory_index_support.py`
- `tests/test_onboard_huballd_curator.py` `tests/test_refine_cli.py`
- `tests/test_alert_refinement_repeat.py` `tests/test_verbs_memory_recall.py`
- `tests/fixtures/plan26_memory_index_head/**` `tests/fixtures/handoff_envelopes/**`
- `tests/test_task_cli_session.py` `tests/test_same_as_audit.py`
- `tests/test_plan7_10_remedy_r4.py`
- `scripts/gmd_memdir.py`
- `.claude/recall-checks/**`

## STM, focus and sessions {#stm}

The STM ring and its capture, focus and the composite, use observations, the session index and transcripts.

- `src/refmatrix/stm.py` `src/refmatrix/stm_capture.py` `src/refmatrix/composite.py`
- `src/refmatrix/use_observations.py` `src/refmatrix/session_ingest.py`
- `src/refmatrix/session_launchctl.py` `src/refmatrix/cctree.py`
- `src/refmatrix/cli/focus_cmds.py` `src/refmatrix/cli/session_cmds.py`
- `tests/test_stm*.py` `tests/test_session_*.py` `tests/test_composite.py`
- `tests/test_use_observations.py` `tests/test_cctree_web.py` `tests/test_injection_capture.py`
- `tests/fixtures/injection_capture/**` `tests/test_agent_context_usage.py`
- `tests/fixtures/agent_usage/**`
- `tools/cut_agent_usage_fixture.py`

## Instructions and context delivery {#instructions}

Hook generation, units and their dispatcher, checks, composition, practices and stacks, agent limits and launches, the templates and their installed copies, the code areas and (plan 36) the pool.

- `src/refmatrix/instructions.py` `src/refmatrix/hooks.py` `src/refmatrix/search_hooks.py`
- `src/refmatrix/hook_budget.py` `src/refmatrix/hook_reports.py` `src/refmatrix/hook_writes.py`
- `src/refmatrix/compose.py` `src/refmatrix/practices.py` `src/refmatrix/stacks.py`
- `src/refmatrix/init_agents.py` `src/refmatrix/upgrade.py` `src/refmatrix/checks.py`
- `src/refmatrix/agent_limits.py` `src/refmatrix/agent_ledger.py` `src/refmatrix/shell_calls.py`
- `src/refmatrix/templates/**` `src/refmatrix/code_areas.py` `src/refmatrix/switches.py`
- `src/refmatrix/cli/admin_cmds.py`
- `.claude/agents/**` `.claude/skills/**` `.claude/triggers/**` `.claude/checks/**`
- `.claude/rules/**` `.claude/commands/**` `.claude/hooks/**` `.claude/rmx-*`
- `.claude/settings.json` `.claude/statusline.sh` `.claude/PROJECT_PROFILE.md`
- `.claude/p20-0/**` `.claude/code-areas.md`
- `scripts/checks/**`
- `tests/test_instruction_*.py` `tests/test_hook*.py` `tests/test_hooks*.py`
- `tests/test_search_hooks.py` `tests/test_composition.py` `tests/test_agent_limits.py`
- `tests/test_agent_env.py` `tests/test_upgrade.py` `tests/test_install_commands_user_level.py`
- `tests/test_repo_hooks_in_sync.py` `tests/test_git_hooks_and_store_guard.py`
- `tests/instruction_units_support.py` `tests/fixtures/instruction_units/**`
- `tests/fixtures/agent_ledger/**` `tests/test_inflight_registry.py`
- `tests/test_pointer_error_surfacing.py` `tests/test_rule_docs_in_graph.py`
- `tests/fixtures/rmx_gmd_pass_raises.py` `tests/test_learn_toggle_hook.py`
- `tests/test_worker_qos_and_hook_path.py`

## Store and daemon {#store-daemon}

The catalog, vectors, slots and replica, partitions, the daemon and its supervision, the jsonl ledger helper, the watcher.

- `src/refmatrix/store.py` `src/refmatrix/daemon.py` `src/refmatrix/duckdb_catalog.py`
- `src/refmatrix/backend.py` `src/refmatrix/vectors.py` `src/refmatrix/replica_merge.py`
- `src/refmatrix/partitions.py` `src/refmatrix/launchctl.py` `src/refmatrix/scheduler.py`
- `src/refmatrix/subproc.py` `src/refmatrix/jsonl_ledger.py` `src/refmatrix/discovery.py`
- `src/refmatrix/workdir.py` `src/refmatrix/watch.py` `src/refmatrix/fingerprint.py`
- `src/refmatrix/edge_records.py` `src/refmatrix/ingest_records.py`
- `src/refmatrix/cli/daemon_cmds.py` `src/refmatrix/cli/catalog_cmds.py`
- `src/refmatrix/cli/vectors_cmds.py` `src/refmatrix/cli/removal_cmds.py`
- `tests/test_daemon_*.py` `tests/test_store_*.py` `tests/test_duckdb_*.py`
- `tests/test_vectors.py` `tests/test_replica_merge*.py` `tests/test_partition*.py`
- `tests/test_launchctl_label.py` `tests/test_launchd_path_deterministic.py`
- `tests/test_subproc_workers.py` `tests/test_watch.py` `tests/test_fingerprint.py`
- `tests/test_snapshot_*.py` `tests/test_slot_rotation_drift.py`
- `tests/test_cli_store_rotation.py` `tests/test_dual_write_purge.py`
- `tests/test_purge_path_batched_lance.py` `tests/test_lance_drop_failures_loud.py`
- `tests/test_fragment_*.py` `tests/test_bulk_*.py` `tests/fixtures/bug178_head_golden.json`
- `tests/test_rebuild_from_log.py` `tests/test_repair_entities.py`
- `tests/test_factslog_compaction.py` `tests/test_flag_crud.py` `tests/test_untrack.py`
- `tests/test_clear_tracked_stamps.py` `tests/test_embed_*.py` `tests/test_single_backend.py`
- `tests/test_fork_safety_reexec.py` `tests/test_bigop_nonblocking.py`
- `tests/test_stop_deadline.py` `tests/test_catalog_measure.py` `tests/test_adjacency_cache.py`
- `tests/test_reupsert_staleness.py` `tests/test_log.py` `tests/held_writer.py`
- `tests/test_runtime_identity_surface.py`

## Ingest and sync {#ingest}

Ingest, sync, extractors, enrichment, terms, the learn queue.

- `src/refmatrix/ingest.py` `src/refmatrix/sync.py` `src/refmatrix/enrich.py`
- `src/refmatrix/identifier.py` `src/refmatrix/coref.py` `src/refmatrix/terms.py`
- `src/refmatrix/learn_queue.py` `src/refmatrix/learn_switch.py`
- `src/refmatrix/cli/ingest_cmds.py` `src/refmatrix/cli/learn_cmds.py`
- `tests/test_ingest_*.py` `tests/test_sync_*.py` `tests/test_derive_*.py`
- `tests/test_called_by_derive.py` `tests/test_learn_*.py` `tests/test_coref.py`
- `tests/test_js_extract.py` `tests/test_ts_extract.py` `tests/test_phrase_miner.py`
- `tests/test_reingest.py` `tests/test_structural_signal.py` `tests/test_tf_norm.py`
- `tests/test_workflow_ignore.py` `tests/test_graph_landing.py`
- `tests/test_daemon_learn_guard.py` `tests/test_patch_tldr.py`
- `tests/test_memory_tags_taxonomy.py`
- `scripts/patch-tldr.py`

## Retrieval {#retrieval}

Search, query, recall, context, scan-prompt, ranking, the PRIMER, grep, telemetry of deliveries.

- `src/refmatrix/search.py` `src/refmatrix/query.py` `src/refmatrix/recall.py`
- `src/refmatrix/recall_pack.py` `src/refmatrix/context.py` `src/refmatrix/scan.py`
- `src/refmatrix/pagerank.py` `src/refmatrix/ppr.py` `src/refmatrix/assoc.py`
- `src/refmatrix/reinforcement.py` `src/refmatrix/primer.py` `src/refmatrix/graphread.py`
- `src/refmatrix/kwic.py` `src/refmatrix/helix.py` `src/refmatrix/telemetry.py`
- `src/refmatrix/cli/query_cmds.py` `src/refmatrix/cli/search_cmds.py`
- `src/refmatrix/cli/scan_cmds.py` `src/refmatrix/cli/grep_cmds.py`
- `src/refmatrix/cli/graph_cmds.py`
- `bin/**`
- `tests/test_context*.py` `tests/test_scan_*.py` `tests/test_grep*.py` `tests/test_rmxgrep.py`
- `tests/test_recall*.py` `tests/test_rerank*.py` `tests/test_reinforcement*.py`
- `tests/test_rrf.py` `tests/test_hybrid_recall.py` `tests/test_ppr_degree_walk.py`
- `tests/test_rank_modifiers.py` `tests/test_content_rank_*.py` `tests/test_kwic.py`
- `tests/test_helix.py` `tests/test_locate.py` `tests/test_describe.py`
- `tests/test_concept_timeline.py` `tests/test_read_*.py` `tests/test_score_injection_blocks.py`
- `tests/test_rewriter_wrapper_resolution.py` `tests/fixtures/injection_score/**`
- `tests/test_surface_parity.py` `tests/test_telemetry_*.py` `tests/test_session_raw_link.py`
- `tests/fixtures/plan25/**`
- `scripts/score-injection-blocks.py`

## Hub and models {#hub}

The hub, the bus, the shared model workers, the web UI.

- `src/refmatrix/hub.py` `src/refmatrix/bus.py` `src/refmatrix/modelsrv.py`
- `src/refmatrix/models_local.py` `src/refmatrix/embed_worker.py` `src/refmatrix/embedder.py`
- `src/refmatrix/reranker.py` `src/refmatrix/net.py` `src/refmatrix/ui/**`
- `src/refmatrix/cli/hub_cmds.py`
- `tests/test_hub*.py` `tests/test_bus*.py` `tests/test_modelsrv.py`
- `tests/test_models_offline.py` `tests/test_embedder.py` `tests/test_reranker.py`
- `tests/test_net.py` `tests/test_ui_server.py` `tests/test_shared_worker_readoption.py`
- `tests/test_worker_budget_invariant.py` `tests/fixtures/bus_wake_rows.json`

## Verbs, CLI core, MCP and the mod {#verbs}

The verb registry and host, the CLI core and verb commands, the MCP server, the mod and its generator.

- `src/refmatrix/verbs.py` `src/refmatrix/verbs_host.py` `src/refmatrix/httpsock.py`
- `src/refmatrix/mcp.py` `src/refmatrix/modctl.py` `src/refmatrix/modgen.py`
- `src/refmatrix/caller.py` `src/refmatrix/envknob.py`
- `src/refmatrix/cli/__init__.py` `src/refmatrix/cli/__main__.py`
- `src/refmatrix/cli/verb_cmds.py` `src/refmatrix/cli/mod_cmds.py`
- `mod/**`
- `tests/test_verb*.py` `tests/test_mcp_*.py` `tests/test_mod_*.py` `tests/test_modgen.py`
- `tests/mod_fixtures.py` `tests/http_unix_support.py` `tests/test_phase8_mcp_sched.py`
- `tests/test_cli_time_phases.py` `tests/test_import_layering_census.py`
- `tests/test_split_module.py` `tests/transport_guard.py` `tests/fixtures/transport_errors.json`
- `tests/test_refmatrix.py` `tests/test_v2_features.py` `tests/test_store_identity.py`
- `tools/split_module.py` `tools/split_maps/**`
- `scripts/gen-cli-tree.py`
- `.claude-plugin/**`

## Lanes and test infrastructure {#lanes-tests}

Test fixtures shared across features, the sandbox, timing and tiering, the lanes and the nightly suite.

- `tests/conftest.py` `tests/devbin.py` `tests/fake_rmx.py` `tests/tiering.py` `tests/timing.py`
- `tests/shard_weights.json` `tests/wallclock_allow.json` `tests/sandbox_site/**`
- `tests/test_sandbox_*.py` `tests/test_test_lanes.py`
- `tests/test_suite_runs_from_any_checkout.py` `tests/test_timing_helpers.py`
- `tests/suite_health_tree.py` `tests/fixtures/suite_health/**` `tests/test_live_log_guard.py`
- `tests/test_pyc_invalidation.py` `tests/task*_support.py` `tests/task3_7_helpers.py`
- `tests/test_declared_python_floor.py` `tests/test_repo_guards.py`
- `tools/pyc_guard.py`
- `scripts/lane-*` `scripts/ptest*` `scripts/test-lane-*` `scripts/nightly*` `scripts/shard_*`
- `scripts/sandbox-proof.sh` `scripts/launchd/**` `scripts/repo-guards.py`
- `docker/**`

## Process {#process}

workflow/ (plans, specs, ledgers, briefs, reviews, the registry) and the scripts that keep it.

- `workflow/**`
- `scripts/bsd-tally.py` `scripts/bug-registry-tidy.py` `scripts/pop-drift.py`
- `scripts/flow-report.py` `scripts/spec-history.py` `scripts/check-ledger-anchors.py`
- `scripts/utilization.py` `scripts/triage-prepass.py` `scripts/agent-*.sh`
- `scripts/littlebig-clones.sh` `scripts/merge-master.sh` `scripts/archive-transcripts.sh`
- `scripts/sdd/**` `scripts/stats-*.py` `scripts/rmx-master`
- `tests/test_deferrals_clean.py`
- `review-output/**`
- `.github/**`
- `CLAUDE.md` `handoff.md` `ISSUE-*.md`

## GMD and docs {#gmd-docs}

docs/, the GMD toolkit and its gate.

- `docs/**`
- `tools/gmd/**`
- `scripts/lint-gmd.sh` `scripts/check-gmd-parity.py` `scripts/check-rel-landing.py`
- `tests/test_gmd_*.py` `tests/gmd_gate_tree.py` `tests/test_docs_generated.py`
- `README.md` `SETUP.md`
- `.gmd/**`

## Evals {#eval}

The eval harnesses.

- `eval/**`
- `scripts/t03_*.py`
- `tests/test_longmemeval_*.py`

## Release and deploy {#release-deploy}

Packaging, the version, the deploy and backup scripts.

- `pyproject.toml` `requirements*.lock` `LICENSE` `refmatrix.iml` `.gitignore` `install.sh`
- `src/refmatrix/__init__.py`
- `scripts/backup.sh` `scripts/check-generated.sh` `scripts/template-versions.py`
- `tests/test_deploy_binary_identity.py` `tests/test_version_single_source.py`
- `tests/test_hook_install_and_promote.py`
````
