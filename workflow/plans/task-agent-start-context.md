---
gmd: "0.1"
id: task-agent-start-context
title: "Task 36.5 (was I1.g): the agent-start pack: every subagent starts with its rules, the split lesson block for its brief and the top of the primer, each start a ledger row, measured live"
tags: [task, plan-36, plan-32, hooks, subagents, context, lessons, instructions]
metadata:
  node_type: task
  status: approved
  kind: feature
  pop_row: 36
  plan: plan-36-context-exposure
  created: 2026-11-14
  updated: 2026-12-08
  author: ch-architect (Fable 5.2); re-specced as 36.5 by ch-architect arch-365 (Opus 5.5)
---

# Task 36.5 (was I1.g): the agent-start pack {#root}

> Status: re-specced in place 2026-12-08 as plan-36's 36.5 (L616, L617): the split block
> replaces I1.g's recall block; I1.g left row 7 (POP row 3 points here). Drafting; the lead
> approves. **Large** (hook output is a shared path): a RED agent (well over 8 rows, L613) and
> GREEN apart, mutations, one ch-bsd pass at its merge (L559). Built in 0.95.0 or later, never
> 0.94.0 (L549), after 36.1's merge (its areas and brief mapping). Its entries go live at the
> install window the lead sets with its release. Read at `9c4e1e4e`, rulings to L620. Subjects:
> `instructions` (the entries, the pack, the ledger), `memory` (the pool's homes), `retrieval`
> (the orders and the fill), `lanes-tests`.

rel: implements -> [[refmatrix/adr-0007-instruction-architecture#contract]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#ledger-writers]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#amend-8]]
rel: implements -> [[plan-36-context-exposure#tasks]]
rel: part-of -> [[plan-36-context-exposure]]
rel: derives-from -> [[plan-32-instruction-architecture]]
rel: derives-from -> [[open-questions#answered-37b7498f]]
rel: derives-from -> [[plan36-confirm-2026-12-08#decision-list]]
rel: derives-from -> [[plan36-lexical-graph-2026-12-08#prereg-arms-list]]
rel: derives-from -> [[plan36-scope-baseline-2026-12-08#prereg-arms-list]]
rel: derives-from -> [[ledger-rulings#rulings]] {row="L613, L616, L617, L619, L620"}
rel: depends-on -> [[instruction-probes-2026-11-25#verdicts]]
rel: derives-from -> [[agent-brief-arch-365#amendments]]
rel: specified-by -> [[refmatrix/adr-0009-context-pool-and-selection#amend-split]]
rel: depends-on -> [[task-36.1-code-areas#d6-brief]]
rel: depends-on -> [[task-I1.b0-probes#verdicts]]
rel: depends-on -> [[task-I1.b2-marker-and-ledger#d7]]
rel: depends-on -> [[plan-of-plans#queue]]

## Goal {#goal}

Measured 2026-11-14 over 30 subagent transcripts: 4 of 30 saw any injected refmatrix
context, and 522 of their 662 `rmx` calls were greps that fall back to `rg` in a clone. The
session's prompt scan and SessionStart recall never fire for a subagent. After this task a
subagent starts with the rules that bind every agent, the lessons the split block selects for
its brief, and the top of the primer, and each start is a ledger row. {#goal-body}

The lesson block is the one the confirmation carried forward: on 89 subagent misses it held
the prior for 32 against the unscoped block's 17 at 4 KB (p = 0.0059), though the 43 held-out
rows alone gave 13 against 9 (p = 0.39) and reach is not use
([[plan36-confirm-2026-12-08#answer-list]], `#limits-list`). So it ships with a live measure
([[#d11]]). {#goal-split}

The probe this task began with is done: [[task-I1.b0-probes#verdicts]] P9 names the
SubagentStart envelope's fields and shows that injected context reaches the subagent. {#r0}

## What is built {#design}

- **D1 The entry is the dispatcher's.** `rmx rules fire --event SubagentStart` is rendered
  when `SubagentStart` is in the recorded `instructions` option. `hook_budget` gains
  `agent_start` with its command row, at the command's whole budget
  (`HOOK_COMMAND_BUDGET_BYTES`, 9,500 B; I1.g had 9,000 B), since the command has no other
  channel and an 8 KB block must fit beside the units ([[#d5]]), and the block's budget
  `AGENT_START_BLOCK_BYTES` ([[#d9]] 6), checked at import to be below `agent_start`. No mod
  serves SubagentStart (the mod's `agent.spawn` records types only), so the entry carries no
  mod-live early exit; row 7's mod transport later re-wires the generated entries only (L617).
  {#d1}
- **D2 Two labelled blocks, the most important first.** (1) The inject units bound to
  `SubagentStart` for this agent type. Two ship here: `agent-lookups` (R137, refmatrix's own:
  the store answers for `master`; look things up with `scripts/rmx-master` read verbs or the
  read-only MCP tools; a clone's own changes are read from its files) and
  `agent-no-registry-ids` (R161, template). (2) **The split block** ([[#d9]]), its header line
  its label. The primer is not in the pack (L620): [[#d14]] delivers it with the agent's first
  tool call, so B never costs it bytes. ADR 0009 orders a pack units, lessons, knowledge
  ([[refmatrix/adr-0009-context-pool-and-selection#select-pack]]); the knowledge comes at the
  first tool call. `agent-lookups` also says the primer arrives there or is already in the
  agent's instructions, and to start lookups from it: an instruction an agent may skip is not
  a delivery, so it only names [[#d14]]. {#d2}
- **D3 A SubagentStart inject needs no fallback.** P9 showed `additionalContext` from
  SubagentStart reaching foreground, background and forked agents. So `mode: context` on that
  event compiles and is delivered whatever `CONTEXT_VERIFIED` says (moot since I1.v, L340:
  `_check_probes` refuses nothing). {#d3}
- **D4 The parent builds the block.** The SubagentStart envelope holds no task prompt (P9);
  the prompt is in the parent's PreToolUse on `Agent`. There the dispatcher builds the split
  block for `tool_input.prompt` ([[#d9]]) in its own process, from files only: it never calls
  the daemon, so a busy or absent daemon changes nothing. The step is bounded by
  `RMX_SPAWN_BLOCK_BUDGET_S` (3 s; 0 is a deadline already past), a deadline checked before
  each file it reads and before each phase; past it, or on an error, the pack holds the skip
  line `lessons: skipped (<cause>)` and the cause. It writes the
  pack (the block, its items' row fields, the `selected` counts, the call's `name`, the agent
  type, `prompt_id` and its write time on the instruction clock) to
  `stm/<session>.emitted/spawns/`, one file per call, named by time, `subagent_type` and
  `prompt_id` through `stm._safe`. SubagentStart takes the oldest file for its session, agent
  type **and `prompt_id`** and deletes it; a pack of another `prompt_id` is never delivered; a
  file older than 120 s is reaped, never delivered, by any start or PreToolUse of the session
  (M4). SubagentStart reads files only. **A call the PreToolUse dispatcher denies or gates
  writes no pack** (it spawns nothing); its retry writes the one the start takes
  (bsd-i1g-early B1, settled against risk 3). The step's deadline is the smaller of its own
  bound and what is left of the dispatcher's (`fire_budget_s`). {#d4}
- **D4b The mod path** (the lead on ask 3, (a)). In a mod-live session the PreToolUse half
  runs in the mod: `tool.check` calls `rmx_rules_fire` with `envelopeOf`'s envelope
  (`mod/src/rules.ts`), the same step on the verb host's read lane; the SubagentStart entry
  stays the shell's ([[#d1]]). `envelopeOf` carries no `prompt_id` today. GREEN first probes
  the engine's `tool.check` event for an Agent call (its keys, as P10's evidence records
  them); if it carries the prompt id, `envelopeOf` passes it as `prompt_id`. Without one, the
  pack is written with `prompt_id` null, and a start takes the oldest such pack of its
  session and type only when no pack holds its own `prompt_id`; that `spawned` row's cause
  includes `no-prompt-id`, counted and shown by the live measure ([[#d11]]). A pack of another
  non-null `prompt_id` is still never delivered, and a gated or denied call still writes no
  pack on either path. The residue on that path: a declined ask's orphan can reach the next
  start of its type within 120 s, and that start's row says `no-prompt-id`. The mod change ships with the mod release that carries 36.5. {#d4b}
- **D5 The ladder and the spawn's total.** The pack is the units at their compiled bytes plus
  the block at B (4,096, 6,144 or 8,192 B, [[#d9]] 6), at most 9,500 B (`agent_start`). Over
  the channel the block loses lines from its end (the relevance half's tail first, then the
  strength half's), each lost item a `dropped_bytes` row; then units follow I1.b3's overflow
  rule. With about 1 KB of units nothing is cut at 4 or 6 KB; at 8 KB the block loses tail
  lines once the units pass about 1.2 KB. The two units' compiled sizes are printed by AC-1's
  import check, so the total is known per release. The primer's bytes are [[#d14]]'s, on the
  first tool call's channel. {#d5}
- **D6 The rows.** One `spawned` row per start (schema 1: agent type, bytes, the units
  carried, the cause of any skip or drop) and one `preloaded` row per skill in that agent
  file's `skills:` list; an agent type with no file here gets none, with the cause. The split
  block adds schema-2 rows ([[refmatrix/adr-0009-context-pool-and-selection#once-row]], as
  amended by `#amend-split`): one `injected` row per item (`item` its key, `item_sha` the first
  12 hex of the delivered line's sha256, `kind`, `mode`, `areas`, `type` `split-s` or
  `split-r` by the half that placed it, `bytes` the line's) and one `selected` row per start
  (`name` the call's `tool_input.name` or null; `counts`: the pool by kind, the strength half's
  tier-0 and tier-1 candidates, the items with a BM25 score above 0, the bytes of each half,
  the absent homes, the unreadable item files, the step's elapsed ms, the cue's area ids,
  `brief_found` (whether the brief file the prompt names was found, 36.1 D6 1) and `hop_docs`
  (the spec and plan docs the hop read)). No prompt, gist, path or description text in any row. A v-2 row has exactly
  `v`, `ts`, `session`, `agent_id`, `agent_type`, `event`, `tool`, `item`, `item_sha`, `kind`,
  `mode`, `areas`, `type`, `outcome`, `bytes`, `cause`, `name` and `counts`, null where one
  does not apply; `append_ledger_row` takes it and refuses any other key, as it does for v 1;
  `telemetry.instructions_view` groups a v-2 row by `item`. {#d6}
- **D7 It never fails a spawn.** Any error ends at exit 0 with what could be built, and is
  counted by I1.b3's failure counter; an unreadable item file is counted on the `selected` row
  and written once to that counter with its path, said at the next SessionStart. {#d7}
- **D8 The block's cost has a band, written before the run.** The added wall time of the
  parent's PreToolUse per spawn, over 20 spawns on this repo's real homes: a p95 of at most
  1 s → the block ships; over it → the numbers go to the lead before the merge (the remedy, a
  pool index keyed by each home's path, size and mtime, is then a decision, not built here).
  A prototype of [[#d9]] at `9c4e1e4e` (arch-365's scratchpad, not committed) built the block
  in 0.52-0.72 s in a bare Python process: 1,557 items, 389 reports; the reports scan 0.17-0.34
  s and the item fields 0.20 s are the largest phases. The same band holds [[#d14]]'s cost: the
  added wall time of a subagent's first tool call (one dispatcher process, the transcript head
  read, the primer's text), p95 over the same 20 spawns. {#d8}
- **D9 The split block** (L616 (1)): the confirmation's arm SP, ported from the code that
  measured it, with the deviations listed in [[#d10]] and nothing else. {#d9}
  1. **The pool** is every item in its home when the step runs, read as
     `plan36-replay-2026-12-07/replay.py` reads it (`load_memory_items`, `load_repo_items`,
     `registry_rows`, `bullet_blocks`): from the project's memory dir (`handoff.default_memory_dir`,
     the bridge's rule; `MEMORY.md` and `savestates/` skipped), an impression per `{#imp-*}`
     bullet (key `<id>#<anchor>`) or per file (key the id), a feedback memory, a fact (project
     or reference), and no other memory type; from the working tree,
     `workflow/bullshit/IMPRESSIONS.md` bullets (key
     `bsd-impressions#<anchor>`), the class fixes `workflow/bullshit/*PATTERN*.md` (key the
     frontmatter id, lowercased), the registry rows of `workflow/bug_registry.md` and
     `workflow/finished/bugs.md` in either form (key `bug-N`), and the `workflow/spec-lessons.md`
     list lines that carry their own anchor (key `spec-lessons#<anchor>`). An absent home
     gives no items and is counted.
  2. **An item's fields:** `gist` (an impression bullet's first sentence after its date
     prefix; a standalone impression's, feedback's, fact's or class fix's title; a registry
     row's first root-cause sentence; a spec lesson's first sentence; capped at 160 B as
     `replay.cap` does); `text` for areas (a bullet's line, a file's whole text, a registry
     row's `Files` cell); `doc` for BM25 (`gist`, a space, then the first 600 B of the item's
     source: a memory body after its frontmatter, the bullet line, a PATTERN body, the whole
     registry row); `strength` (a registry row's `Seen`, else 1 plus the distinct ch-bsd
     reports, `workflow/bullshit/*.md` without `OPEN.md`, `CLOSED.md`, `IMPRESSIONS.md`,
     `IMPRESSION_ANCHORS.md` and `INDEX.md`, whose text names one of its aliases by
     `replay.KEY`); `areas` (the areas of the paths and module references `replay.paths_in`
     finds in its `text`, [[#d10]]).
  3. **The cue:** the prompt, the brief it names and the specs and plans that brief names, one
     hop, mapped by `code_areas.brief_areas` (36.1 D6) to the cue's areas; the cue text is the
     prompt, the brief and each hop doc's text.
  4. **The strength half (S):** items whose areas meet the cue's (tier 0) and items with no
     area (tier 1), ordered by tier, strength descending, overlap descending (the cue areas the
     item meets), key.
  5. **The relevance half (R1u):** the whole pool by BM25 of `doc` against the cue text
     (`lexical.bm25_order`: `ranking.tokens` and its stopwords, each distinct cue token a term,
     IDF `ln(1 + (N - df + 0.5) / (df + 0.5))` over the whole pool, k1 1.2, b 0.75), ties by
     strength descending, then key.
  6. **The fill** (`lexical.fill_split`, `arms.line_of`): the header
     `Lessons for this brief's areas (gist, id):`, then `- <gist> (<key>)` lines, a leading
     `impression_bsd_` dropped from the key; b = B, header counted; S fills to b/2 and stops
     at its first line that does not fit; R1u then fills to b, skipping keys already in the
     block, and stops at its first line that does not fit. **B is a knob,
     `hook_budget.AGENT_START_BLOCK_BYTES`: 4,096, 6,144 or 8,192 B** (L619, L620):
     meas-struct's pre-registered rule (its A3) decides it before GREEN's merge, on SP-36.1 (**decided: 6,144 B**, the lead, [[plan36-structure-2026-12-08#decision]]: 8 KB beats 4 KB, p 0.0039, and 8 KB does not beat 6 KB, p 0.063)
     (the rule this task builds, [[#d10]] 1; the lead, A1), SP reported beside it: paired exact
     McNemar of 6 KB against 4 KB and of 8 KB against 6 KB, Holm; B is the smallest budget that
     no larger one beats at p < 0.05. The halves stay half and half at every value; the primer
     is outside the pack ([[#d14]]), so no B cuts it. `RMX_AGENT_START_BLOCK_BYTES` overrides the constant (a positive integer below
     `agent_start`; any other value raises naming the variable, as `fire_budget_s` does), so
     AC-4 runs a case at each B.
  7. **Nothing else:** no mode weight (the mode is recorded only,
     [[refmatrix/adr-0009-context-pool-and-selection#modes-contract]] 6), no push threshold, no
     held set, no kind label. The orders, the fill and the render are pure functions over
     items that already carry their fields, so the replay harness can call them with its own
     items ([[#ac-16]]).
- **D10 Deviations from the measured rule, and how each is checked.** {#d10}
  1. **The areas are 36.1's** (the lead on ask 2, (a); one vocabulary, Q325): the item's and
     the cue's areas come from `.claude/code-areas.md` and D6's mapping, and `process`,
     `gmd-docs` and the table's `shared` files read as no area in the strength half, as the
     replay's `HUB_PREFIX` did. The replay's map differs elsewhere too (modules that changed
     area, tests by feature glob, the hop over the `specs` globs rather than
     `workflow/plans/` and `docs/adr/` paths plus `task-*` ids). **Check:** meas-struct re-runs
     the SP arm on the 89 rows with 36.1's table in place of `area_of` and the cue and reports
     its 4 KB reach beside 32; a drop goes to the lead before GREEN starts. No test.
  2. **The gists are mechanical** for every item: no hand gists (the priors had them in the
     replay, which favoured the relevance half, [[plan36-confirm-2026-12-08#limits-list]]) and
     no M9 gists (a measurement file). Covered by the live measure.
  3. **The pool is now, not a cut:** every item in its home at the call, today's memories
     included. Covered by the live measure.
- **D11 The live measure** (L616 (1)). {#d11}
  1. **Recorded at delivery:** D6's rows, kept 90 days in the instruction ledger: per start
     the agent type, the call's name and the counts; per item its key, kind, areas and half.
  2. **Reach, read at each release:** every finding record (BULLSHIT-level or GATE; its
     `class` and `prior`) and registry row (its `Prior` cell's class and anchor) opened in the
     release's range whose class is `retrieval-miss` or `salience-miss`. Its **author** is the
     one `selected` row's `name` that the row's text or its finding's report names; none or
     several leave it unjoined, counted. A joined row is **eligible** when its prior is a pool
     kind its home held before the start, **reached** when the prior's key is among that
     start's `injected` items (by half). A reached row is a delivered lesson that did not
     prevent the miss. A start whose `brief_found` is false had a prompt-only cue; its rows
     are counted apart. Beside it, the subagent misses per 100 subagent launches, release over
     release (plan-36 `#measures`, "Subagent reach").
  3. **Use is not read from reach.** Per delivered item, the started agent's transcript
     (`<session>/subagents/agent-<agent_id>.jsonl` under the project's transcript dir, the
     path the launch ledger derives) is read for `cited` (an assistant message or
     tool input names the key), `opened` (a tool call fetches it: `memory get <key>`, a Read
     of its file, a grep for its key) or `not-seen`. A proxy, said as one.
  4. **The surface:** `scripts/flow-report.py` gains an `agent-start lessons` section (counts
     and ids only, read-only). The release commit's body already carries the flow report
     (release-deploy `#checklist-release` step 4), so the section is in every release report
     from the first release after 36.5's install window. 36.7's `rmx review context` takes the
     reader over when it lands; flow-report then prints its output.
- **D12 What 36.4 keeps when `select` absorbs this** (the brief's rule 3). {#d12}
  1. For `SubagentStart`, `select` returns D9's block byte for byte on the same pool and cue:
     36.5's AC-11 and AC-12 cases move to `select`'s entry unchanged. A change to the halves,
     the dedupe, the orders, the fill or the cue is a replay first, pre-registered, against
     the block's reach on the confirmation's rows at the shipped B (SP-36.1's, from D10's
     re-run; SP's was 32 of 89 at 4 KB).
  2. The schema-2 rows of D6, so the live series is continuous across the switch.
  3. No daemon on the agent-start path: when the pool moves to the replica, a rebuild from
     the homes reproduces D9's items (L570's parity) before `select` reads it.
  4. The mode stays recorded only for this channel until 36.4's measure, and a mode weight
     applies only after a replay shows no loss.
  5. The held set: the items a start delivered are held for the context's later channels (its
     once entries seeded from the start's `injected` rows); a held filter **at** the start
     changes the block and is a replay first.
  6. 36.2's one parser replaces D9's home reader and must yield the same items, or say each
     difference; a `pool.gist` it backfills changes the block and is read by the live measure.
  7. The primer stays out of the start pack and comes once per agent at its first tool call
     ([[#d14]]), held where the agent's instructions already hold it; in `select` it is the
     knowledge step of that PreToolUse.
- **D13 The seam for L616 (3).** A structure block (a tldr map, a GMD outline or the
  `rmx context` bundle of the touched files) that passes meas-struct's pre-registered rule
  joins 36.5 as an **event-time** block, not in the start pack: at the dispatcher's PreToolUse
  on `Edit`, `Write` and `NotebookEdit` (ADR 0009's tool-event cue, the touched path), once per
  context and file, under its own `hook_budget` channel, writing D6's rows with `type`
  `structure-<kind>`. What decides it: meas-struct's verdict (a block beats its baseline after
  Holm at 2 or 4 KB), then the lead's spec of it, its format shipped with a live A/B (L616 (3))
  on U1's sticky hold-out hash keyed by `agent_id` (`use_observations`). The same A/B is where
  a relational form of D9's lines would ship, if the lead takes it after meas-struct. Nothing
  is built for either here. {#d13}
- **D14 The primer at the agent's first tool call** (L620; probe P12,
  [[instruction-probes-2026-11-25#verdicts]]). The dispatcher's PreToolUse step, on any tool call whose
  envelope holds `agent_id`, once per session and `agent_id`, injects the top of
  `.refmatrix/PRIMER.md` as `context` (no decision, so no denied call): P12 saw PreToolUse
  `additionalContext` reach a foreground, a background and a forked agent at its first tool
  call on 2.1.340; a teammate on the mod path takes it through `tool.check`'s held context on
  that call's result (this repo's teammates receive that channel today), and on the shell path
  it is S7's gate. {#d14}
  1. **Held, not sent twice.** Before injecting, the step reads the agent's transcript
     (`<session>/subagents/agent-<agent_id>.jsonl` beside the session's transcript, the path
     the launch ledger derives), at most its first 512 KB: when an `instructions` attachment
     there holds the primer's first line (the project's `CLAUDE.md` imports the primer, and
     the agent loaded it), the primer is held: nothing is printed and the row says `held`.
     P12 found that attachment written before the agent's first API request; this repo's kept
     transcripts hold the primer in all 40 newest teammates and in 34 of 47 other subagents,
     exactly those holding `CLAUDE.md`'s text, so the import alone is not a delivery. A
     transcript it cannot read, or a primer it cannot find in it, delivers (ADR 0007: when in
     doubt, deliver again).
  2. **Its bytes:** the units that call matches go first; the primer is cut from its tail to
     what `instruction_pre` (6,000 B) leaves, its pointer line (`primer: .refmatrix/PRIMER.md`)
     when nothing is left. No primer file: nothing, counted.
  3. **Once, cheaply.** A marker `stm/<session>.emitted/primer/<agent_id>` is written whether
     the primer was sent or held. The bash prefilter extracts `session_id` and `agent_id` from
     the raw envelope and goes to Python only when the marker is absent or an id falls
     outside `[A-Za-z0-9_-]`; with it present, a call that matches no unit starts no process,
     as today. The cost per spawn: no denied call; one dispatcher process on the first tool
     call when no unit already matched; then a file test per call. On the mod path the verb
     host decides every call already, and the marker is one stat.
  4. **The row:** one schema-2 row per agent, `item` `primer`, `kind` `primer`, `outcome`
     `injected` or `held`, `bytes` the text's, `cause` any cut or a missing file.

## Acceptance criteria {#acceptance}

Through the generated PreToolUse and SubagentStart commands, each run by `/bin/bash -c` with
its envelope on stdin, in a sandbox project with a planted memory dir, planted homes and a
brief and spec on disk; the daemon fixtures only where a row says so. The cases extend
`tests/test_instruction_dispatch.py`. {#acceptance-lead}

- **AC-1 Generated config.** With `SubagentStart` enabled there is exactly one SubagentStart
  entry, with `timeout = DISPATCH_TIMEOUT_S` and no mod-live early exit; without it none;
  `--check` is clean after `--apply` in both; the import-time budget check covers
  `agent_start`. `tests/test_hooks_reproducible.py`. {#ac-1}
- **AC-2 The two blocks, in order.** After the PreToolUse command is fired with an `Agent`
  envelope whose prompt names the planted brief, the SubagentStart command for that agent type
  returns `additionalContext` holding the units, then the split block (its header and the
  planted items AC-11 expects), each labelled, and no primer text; no text of a `skill` unit bound
  to SubagentStart for the type (S2). `…::test_agent_start_blocks`. {#ac-2}
- **AC-3 No daemon on the path:** with no daemon running, the payload carries the units and
  the split block; exit 0. {#ac-3}
- **AC-4 The ladder.** Cases at each B, through `RMX_AGENT_START_BLOCK_BYTES`, with units of
  the shipped two's sizes and a planted 7,836 B primer: `[b-4096]`, `[b-6144]` and `[b-8192]`
  each give units plus a block of at most B and no primer text; the shipped default runs
  without the knob. `[over]`: units and a block that exceed the channel: the payload is
  within it, the block loses lines from its end, each a `dropped_bytes` row, and the units
  are whole. Each case asserts its precondition from the compiled table's sizes (M2).
  `…::test_agent_start_ladder[case]`. {#ac-4}
- **AC-5 The rows.** A start writes one `spawned` row with the agent type, the bytes (equal to
  the stdout payload's length, M1) and the unit ids; one `injected` v-2 row per block item
  with its key, kind, areas, half and line bytes, and one `selected` v-2 row with the name and
  the counts; an agent file with a `skills:` list writes one `preloaded` row per skill; an
  unknown agent type writes none and says why. `[missing-brief]`: a prompt naming a brief file
  that does not exist gives a block from the prompt alone, and its `selected` row's counts say
  `brief_found` false and `hop_docs` 0 (with the brief present: true and the hop's count). No
  row holds prompt, gist, path or description text. `…::test_agent_start_rows[case]`. {#ac-5}
- **AC-6 The right pack reaches the right start.** Two pending calls of different agent
  types: each start gets its own. No pending call: the payload says `lessons: none pending`
  and still carries the units. A file past 120 s (the clock knob) is reaped and
  not delivered, by a start or a PreToolUse of any type (M4). AC-6b and AC-6c below hold.
  `…::test_spawn_pack_pairing[case]`. {#ac-6}
- **AC-6d The mod path.** Through the store's real verb host (`tests/http_unix_support.HostStore`,
  as bug-638's test): `rmx_rules_fire` with an envelope of `envelopeOf`'s shape (no
  `prompt_id`) for an `Agent` call writes the pack; the shell SubagentStart command of that
  session and type delivers it, and its `spawned` row says `cause: no-prompt-id`; a pending
  pack holding the start's own `prompt_id` is taken first; a gated mod-path call writes none.
  `…::test_spawn_pack_mod_path[case]`. If GREEN's probe finds the engine's prompt id, GREEN
  adds `envelopeOf`'s pass-through and its own case in `mod/tests/rules.test.ts`, named in its
  summary. {#ac-6d}
- **AC-7 Busy is not absent, and the bound.** With the writer held by C2's fixture, the
  parent's PreToolUse command returns inside its bound and the start's payload carries the
  split block, with the writer still held (S3). With `RMX_SPAWN_BLOCK_BUDGET_S=0` the pack holds
  the skip line and the `spawned` row its cause; one case at the 3 s default delivers the
  block. `…::test_agent_start_busy[case]`. {#ac-7}
- **AC-8 A SubagentStart `context` inject with no fallback compiles and is delivered**
  (amended by L340: since I1.v, `_check_probes` refuses nothing).
  `tests/test_instruction_units.py::test_apply_accepts_probe_gated_units`. {#ac-8}
- **AC-9 Seen in real agents.** P9's script, pointed at this branch's clone with the entry
  enabled, spawns a foreground, a background, a forked and a teammate agent (S7); each quotes
  the first line of `agent-lookups` and the block's header and first line, and after its first
  tool call the primer's first line, or its `held` row shows its instructions held it. The
  summary pastes the four and D8's measured band. {#ac-9}
- **AC-10 A failure never reaches the spawn** (G1). With `spawns/` unwritable, with a block
  build that raises, and with an unreadable compiled file: both commands exit 0, the
  PreToolUse command still prints the call's own decision (a gate's deny on the first call,
  the retry's brief-gate context), the start returns what it could build, and the failure
  counter gains one row. `…::test_agent_start_failures[case]`. {#ac-10}
- **AC-11 The split block's rule.** On a planted pool whose expected block is computed by
  hand in the test: `[s-order]` tier, then strength, then overlap, then key; `[s-first-misfit]`
  the strength half stops at its first line past B/2 (the shipped `AGENT_START_BLOCK_BYTES`)
  though a shorter later line would fit;
  `[r-order]` the item whose `doc` holds the cue's rarest tokens is the relevance half's first;
  `[r-dedupe]` an item in both halves appears once; `[strength]` a registry row's `Seen`, and
  1 + distinct citing reports with a view file (`OPEN.md`) and a second citation in one report
  not counted; `[area-free]` an item naming only `workflow/` paths is tier 1; `[hop]` an item
  scoped only by a file the brief's spec names is tier 0, and none past the hop; `[absent-home]`
  no `IMPRESSIONS.md` gives a counted absence and a block; `[real-brief]` a verbatim copy of a
  real brief and real registry rows (spec lesson `t-real-input`). `…::test_split_block[case]`.
  {#ac-11}
- **AC-12 The mode is recorded, not applied.** One prompt, three agent types (definitions
  with `mode: building`, `mode: specifying`, none): byte-identical blocks; each `selected` row
  records its mode or null. `…::test_split_block_mode_recorded_only`. {#ac-12}
- **AC-13 The live measure's reader.** On a planted instruction ledger, launch ledger, finding
  records, registry rows and a subagent transcript: `scripts/flow-report.py <base>` prints the
  `agent-start lessons` section with the starts, items by half and kind, eligible and reached
  rows by half, the unjoined count and the `cited` / `opened` / `not-seen` counts; ids and
  counts only. `tests/test_flow_report.py::test_agent_start_section[case]`. {#ac-13}
- **AC-14 D8's band**, measured by GREEN on this repo's homes over 20 spawns and pasted in the
  summary (no test). {#ac-14}
- **AC-15 D10's check**, meas-struct's re-run with 36.1's table (its A1), read by the lead
  before GREEN starts (no test). {#ac-15}
- **AC-16 The benchmark path is the production path.** After GREEN, the confirmation's harness
  calls GREEN's pure functions (D9 4-6) with its own items and areas in place of `arms.py`'s
  and `lexical.py`'s and reproduces SP's blocks at 4 KB and at the shipped B for every author
  of the 89 rows (keys and bytes); a difference is named by row and cause. Run by a
  measurement agent (ch-architect) the lead dispatches after GREEN, from meas-struct's harness
  (no test). {#ac-16}
- **AC-17 The primer at the first tool call** ([[#d14]]). Through the generated PreToolUse
  command: a subagent's first call of any tool carries the primer's top as `context`, its
  second carries none; the main session's calls none; an agent whose planted transcript's
  `instructions` attachment holds the primer's first line gets none and a `held` row; an
  unreadable transcript delivers; a unit matching the same call comes first and the primer is
  cut to the rest of `instruction_pre`; no primer file gives nothing, counted. After the
  marker, a subagent call that matches no unit starts no process. Through `rmx_rules_fire` on
  a real verb host with an `envelopeOf`-shaped envelope, the same once rule holds.
  `…::test_primer_first_tool_call[case]`, `…::test_primer_first_tool_call_mod_path`,
  `…::test_prefilter_starts_no_process[case]`. {#ac-17}

## Early-look ACs (L369, bsd-i1g-early, 2026-11-30) {#early-look}

The early ch-bsd look at I1.g's spec and RED `d1d33de8` ([[bsd-i1g-early-d1d33de8]]). They
stand for 36.5, with "recall" read as "split block"; RED `d1d33de8` is not in the repo's
objects, so 36.5's RED is written new and carries them. **i1g-early-B1 and i1g-early-G1
close at 36.5's GREEN merge** (evidence `fixed <that merge sha>`, reachable from master); their
records' owner is 36.5's GREEN from this spec's approval. {#early-look-lead}

- **AC-6b (B1):** a call the PreToolUse dispatcher denies or gates writes no pack; a gated Agent
  call of type T, its retry, then T's start: the start gets the retry's block and `spawns/` is
  empty.
- **AC-6c (B1):** pairing keys on `prompt_id` too; a pack of another `prompt_id` (a declined ask's
  orphan) is never delivered.
- **RED form (B1):** every pairing case fires the gated call, then its retry; `agent_env` carries
  the start's `prompt_id`; the bound case times the retry (a denied call builds no block, so M11
  would pass vacuously).
- **AC-10 (G1):** as [[#ac-10]].
- **S1:** with SubagentStart listed, the PreToolUse entry renders and its prefilter carries the
  block step's own `Agent` literal; tested in a sandbox with no packaged units (L303 helper).
- **S2:** in [[#ac-2]]. **S3:** in [[#ac-7]]; AC-1 asserts the entry's timeout.
- **S4 (docs):** each pack carries its write time on the instruction clock
  (`RMX_INSTRUCTIONS_NOW`) and the reap reads it, never the file's mtime.
- **S5:** `templates/triggers/agent-no-registry-ids.md` carries `metadata.version: 1.0.0` and its
  `VERSIONS.json` row (`--append`); `test_template_versions` is in GREEN's verify set.
- **S6:** R137 has one home per agent: `agent-lookups` skips agents whose preloads carry it, or
  the role overlays drop the line.
- **S7 (a gate, A1):** nearly every agent here is a named teammate. GREEN's first step, with
  S8, is P9's script spawning a teammate (`Pteam/probe.sh`) with D1's entry: if SubagentStart
  does not fire for it, or its `additionalContext` does not reach the teammate, GREEN stops
  and the numbers go to the lead before the build continues (the live measure would read zero
  here), as D8 and D10 do. The same step re-runs P12 (`run.sh P12`) on GREEN's Claude Code
  and adds the first-tool-call nonce to the teammate spawn: if PreToolUse context does not
  reach any form, GREEN stops the same way and the primer returns to the pack only by the
  lead's ruling. AC-9 repeats both on the built pack.
- **S8:** GREEN's first commit is D1 alone; a lane run there records each case's own E line.
- **M1:** in [[#ac-5]]. **M2:** in [[#ac-4]]. **M3:** the pack name goes through `stm._safe`,
  and pairing uses the same safe form. **M4:** in [[#ac-6]].
- **Merge:** GREEN fetches before `merge-master.sh` (bug-402).

{#early-look-body}

## RED list {#red}

For the RED agent (L613, L617). Each row extends the named file; each is seen failing at the
RED commit on a lane for the E line given, which the RED agent records verbatim. Before D1 is
built, every row that fires the SubagentStart command fails at the command lookup
(`iu.the_command(hooks, "SubagentStart", "rules fire")`); S8's lane run at GREEN's first commit
records each case's own E line. {#red-lead}

| # | test | entry point | state | E (expected) |
|---|---|---|---|---|
| R1 | `tests/test_hooks_reproducible.py` AC-1 cases | `hooks.render_managed`, `rmx install-hooks --apply/--check` | sandbox project, `instructions` with and without SubagentStart | no SubagentStart entry; `KeyError: 'agent_start'` in the budget check |
| R2 | `test_agent_start_blocks` (AC-2, AC-3 as `[daemon-down]`) | the generated PreToolUse, then SubagentStart command | planted homes, brief and spec; no daemon | `expected exactly one generated SubagentStart command containing 'rules fire'; got []` |
| R3 | `test_agent_start_ladder[case]` (AC-4) | both commands | `[b-4096]`, `[b-6144]`, `[b-8192]` through the knob; `[over]` | as R2 |
| R4 | `test_agent_start_rows[case]` (AC-5) | both commands | agent file with `skills:`, unknown type, `[missing-brief]` | as R2 |
| R5 | `test_spawn_pack_pairing[case]` (AC-6, 6b, 6c) | gated call, retry, start | two types; stale pack; other `prompt_id` | as R2 |
| R6 | `test_agent_start_busy[case]` (AC-7) | both commands | C2's held writer; budget 0; default | as R2 |
| R7 | `test_agent_start_failures[case]` (AC-10) | both commands | `spawns/` unwritable; raising build; unreadable compiled file | as R2 |
| R7b | `test_spawn_pack_mod_path[case]` (AC-6d) | `rmx_rules_fire` on a real verb host, then the shell SubagentStart command | `envelopeOf`-shaped envelope with no `prompt_id`; a pack with the start's own `prompt_id`; a gated call | as R2 |
| R8 | `test_split_block[case]` (AC-11) | the PreToolUse command, then the pack file in `spawns/` | planted pool per case | the test's own assertion: no pack under `spawns/` |
| R9 | `test_split_block_mode_recorded_only` (AC-12) | the PreToolUse command, three agent types | three definitions | as R8 |
| R10 | `tests/test_flow_report.py::test_agent_start_section[case]` (AC-13, new file: the script has none) | `scripts/flow-report.py <base>` | planted ledgers, records, registry, transcript | `'agent-start lessons' not in` stdout |
| R12 | `test_primer_first_tool_call[case]` (AC-17) | the generated PreToolUse command, any tool | `[first-call]`, `[second-call]`, `[main]`, `[held]` (a planted agent transcript whose `instructions` attachment holds the primer's first line), `[unreadable-transcript]`, `[units-first]`, `[no-primer-file]` | the test's own assertion: no primer text in the first call's output |
| R13 | `test_prefilter_starts_no_process` new cases `[subagent-after-primer]`, `[subagent-first-call]` (AC-17) | the generated PreToolUse command with the process-start probe the existing cases use | marker present / absent | `[subagent-first-call]`: no process started (no primer leg) |
| R14 | `test_primer_first_tool_call_mod_path` (AC-17) | `rmx_rules_fire` on a real verb host (`HostStore`) | `envelopeOf`-shaped envelope with `agent_id` | no primer in the verb's `context` |
| R11 | `test_this_checkouts_local_units[agent-lookups]`, packaged-unit cases for `agent-no-registry-ids` (`tests/test_instruction_units.py`) | the unit fixtures through the runner | the two units | no case (the units do not exist) |

{#red-table}

## Mutations {#mutations}

| # | Mutation | Must fail |
|---|---|---|
| M1 | the SubagentStart entry is not generated | AC-1 |
| M2 | the split block is placed before the units | AC-2 |
| M3 | SubagentStart builds the block or dials the daemon | AC-3, AC-7 |
| M4 | the primer is put back in the start pack | AC-2, AC-4 |
| M5 | no cap on the payload | AC-4 |
| M6 | the `spawned` row is not written | AC-5 |
| M7 | prompt or gist text is written to a row | AC-5 |
| M8 | the pairing ignores the agent type | AC-6 |
| M9 | a stale pack is delivered | AC-6 |
| M10 | the block step calls the daemon, or no block while the writer is held | AC-7 |
| M11 | the block step has no bound | AC-7 |
| M13 | a failure exits non-zero | AC-10 |
| M14 | the strength half orders by strength alone (no tier) | AC-11 `[s-order]` |
| M15 | a half skips a misfit line and keeps filling | AC-11 `[s-first-misfit]` |
| M16 | the relevance half keeps a key already in the block | AC-11 `[r-dedupe]` |
| M17 | IDF over the strength half's candidates, not the whole pool | AC-11 `[r-order]` |
| M18 | a view file, or a second citation in one report, counts | AC-11 `[strength]` |
| M19 | `process` read as an area | AC-11 `[area-free]` |
| M20 | the hop not followed, or followed twice | AC-11 `[hop]` |
| M21 | the mode reorders kinds | AC-12 |
| M22 | a row counts as reached when its prior is not among its author's items | AC-13 |
| M23 | a null-`prompt_id` pack is taken before one holding the start's own `prompt_id` | AC-6d |
| M24 | a pairing without a prompt id is not said on the `spawned` row | AC-6d |
| M25 | `brief_found` true, or `hop_docs` above 0, when the brief is missing | AC-5 `[missing-brief]` |
| M26 | a case's B ignored (the constant used instead of the knob) | AC-4 `[b-4096]`, `[b-6144]`, `[b-8192]` |
| M27 | the primer sent twice to one `agent_id` | AC-17 `[second-call]` |
| M28 | the primer sent to the main session | AC-17 `[main]` |
| M29 | the primer sent while the agent's instructions hold it | AC-17 `[held]` |
| M30 | an unreadable transcript read as held | AC-17 `[unreadable-transcript]` |
| M31 | the prefilter starts a process on a subagent's call after its marker | AC-17 R13 |
| M32 | the primer placed before the call's units | AC-17 `[units-first]` |

(M12 left with L340.)

## Files {#files}

| File | Change |
|---|---|
| `src/refmatrix/pool.py` (new) | D9 1-2: the homes and the item fields; 36.2's one parser grows from it |
| `src/refmatrix/lesson_block.py` (new) | D9 3-6: the two orders, the fill, the render; pure |
| `src/refmatrix/agent_start.py` (new) | D2, D4-D6, D14: the PreToolUse step, the pack file, pairing and reap, the two blocks, the ladder, the rows, the first-tool-call primer |
| `src/refmatrix/instructions.py` | the dispatcher calls `agent_start` on PreToolUse `Agent` and SubagentStart; `append_ledger_row` takes v-2 rows |
| `mod/src/rules.ts`, `mod/tests/rules.test.ts` | D4b: `envelopeOf` passes the engine's prompt id, only if GREEN's probe finds one |
| `src/refmatrix/telemetry.py` | `instructions_view` reads v-2 rows |
| `src/refmatrix/hooks.py`, `src/refmatrix/hook_budget.py` | the entry; the prefilter's primer leg (D14 3); the `agent_start` channel and its command row |
| `.claude/triggers/agent-lookups.md`, `src/refmatrix/templates/triggers/agent-no-registry-ids.md` | the two units |
| `.claude/code-areas.md` | globs placing the three new modules in `instructions` and the new test file (36.1's lint) |
| `scripts/flow-report.py` | D11's section |
| `tests/test_instruction_dispatch.py`, `tests/test_instruction_units.py`, `tests/test_hooks_reproducible.py`, `tests/test_flow_report.py` (new) | the ACs |
| `docs/INTEGRATION.md` | the hooks section |

GREEN names its module split in the summary if ADR 0006 `#names` moves it.

## Risks (self-audit) {#risks}

1. **Real (SA-1):** AC-9 with real agents; AC-14's band on the real homes; AC-16 re-runs the
   measured harness through GREEN's functions; the lead repeats one spawn in the dev tree at
   the install window and pastes the `spawned` and `selected` rows.
2. **Wiring (SA-2):** every AC fires the generated commands; the pure functions are called
   directly only in addition.
3. **Census (SA-3):** the other PreToolUse producers on `Agent` (I1.d's gates, `rmx handoff
   agent --event check`, the limits step) run in the same fan-out; a gated or denied call
   writes no pack (D4). Both transports of the PreToolUse half: the shell dispatcher, and in
   a mod-live session (every session here: `RMX_MOD_EVENTS` holds `rules`) the mod's
   `tool.check` through `rmx_rules_fire` on the verb host's read lane, files only (D4b,
   AC-6d); the SubagentStart entry is the shell's on both, with no mod-live exit (D1). The
   agent forms: foreground, background, fork, teammate (AC-9). The ledger's readers: `telemetry.instructions_view` and
   `use_observations._units` (through it).
4. **Bound (SA-4):** one deadline over the whole step, checked between the pool, the reports,
   the fields and the fill; SubagentStart reads files only. Worst case added to a spawn: the
   bound, once (D8's prototype: 0.5-0.7 s); [[#d14]] adds one dispatcher process on a
   subagent's first tool call, a bounded transcript read, and then a file test per call.
5. **Busy / down (SA-5):** no daemon on either path; AC-3 with none, AC-7 beside a real held
   writer.
6. **Guards (SA-6):** the stale, no-pending, unknown-agent, other-`prompt_id`, budget-0 and
   absent-home branches are each reached by real files and envelopes (AC-5, AC-6, AC-7,
   AC-11).
7. **Loud (SA-7):** a skip is a line in the payload and a cause on the row; an unreadable
   memory or registry file is counted on the `selected` row and named once in the failure
   counter (D7), said at the next SessionStart.
8. **Handoff (SA-8):** D12 is 36.4's list and D11's reader goes to 36.7, both named here for
   their specs to carry; the structure blocks and a relational form (D13) wait on meas-struct
   and the lead; the overlay rendered as `<role>-local` and the generated `skills:` lists →
   H1.c. Spec lessons: the measured line rule finds 0 in today's `spec-lessons.md` (its
   anchors close wrapped bullets), and no replay cut's pool held one
   (`run-output-confirm-arms.txt`'s pool by kind); ported as measured, and 36.2's parser
   (D12 6) is where they enter; the lead adds that to plan-36's 36.2 row at the merge.
9. **Spec lessons:** `i-decision-against-risks` (D4 settled against risk 3 by B1; D5's order
   checked against the 7,836 B primer); `m-contradicting-specs` (I1.g's own ACs are amended
   in place; ADR 0009 `#select` by `#amend-split`); `i-stale-by-another-task` (36.1 builds
   `code_areas` and the table first; 29b splits giant modules at the start of 0.95.0, so the
   new modules keep `instructions.py`'s part small; GREEN re-reads both at its base);
   `t-real-input` (AC-11 `[real-brief]`).
10. **Bias carried from the measure:** the 43 held-out rows did not confirm the split alone;
   one prior carries 6 of SP's 21 lone rows; reach is not use. The live measure (D11) is the
   check, and its first reading is in the first release report after the install window.

## Open decisions {#open}

None in the design. S7's teammate probe with P12's re-run, D8's band and D10's re-run each go
to the lead before the step they gate.
