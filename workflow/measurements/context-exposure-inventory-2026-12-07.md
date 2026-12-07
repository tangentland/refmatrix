---
gmd: "0.1"
id: context-exposure-inventory-2026-12-07
title: "Context exposure inventory 2026-12-07: every mechanism that puts memories, feedback, impressions, lessons, rules and history in front of an agent, its misses, and three unifying shapes (L557, POP row 36)"
tags: [measurement, context, memory, injection, instructions, inventory, l557]
metadata:
  node_type: measurement
  created: 2026-12-07
  author: ctx-inv (ch-architect)
  base: 7d8a59c7
---

# Context exposure inventory, 2026-12-07 {#root}

Read-only inventory for POP row 36 (L557). The user: "we need a unified mechanism/pattern for
exposing memories, feedback, impressions, etc at the right time, intelligently scoped content
selected from the pool of applicable context, and with the ongoing content managed at write
time". The lead writes the plan from this. {#lead}

rel: implements -> [[agent-brief-ctx-inv]]
rel: derives-from -> [[ledger-rulings#rulings]]
rel: derives-from -> [[refmatrix/adr-0007-instruction-architecture]]
rel: derives-from -> [[exploration-prior-knowledge]]
rel: derives-from -> [[exploration-registry-prior]]
rel: derives-from -> [[exploration-impression-routes]]
rel: derives-from -> [[exploration-meta-associations]]
rel: related-to -> [[task-agent-start-context]]
rel: related-to -> [[plan-34-negation]]
rel: related-to -> [[plan-10-injection-dedup]]
rel: related-to -> [[plan-26-memory-organisation]]
rel: related-to -> [[spec-lessons]]
rel: motivates -> [[plan-of-plans#queue]]

## Headline {#headline}

1. **There are about 20 delivery mechanisms over 7 content pools.** They use 4 packers, 6
   ledgers, 5 scope taxonomies and caps in 6 units (lines, chars, bytes, tokens, counts, k).
   Nothing selects across kinds. {#h-count}
2. **The budget goes to the lead, and the misses are in subagents.** The lead gets about 84 KB
   of always-on text, plus a session-start recall, a prompt recall and (when on) a scan. A
   subagent gets the same always-on text, its agent file, its preloads and the brief. Nothing
   is pushed to it by relevance: the I1.g agent-start pack is not installed. Yet M8 puts all 26
   of its delivery misses (salience plus retrieval) on subagent rows (26 of 53). The lead's 151
   rows have none, but M8's rule R7 labels every lead prior a check-gap, so a lead row cannot
   show a delivery miss in that study. {#h-who}
3. **Salience now outnumbers retrieval.** On the rows labelled since the columns existed, ch-bsd
   has 12 salience misses against 2 retrieval misses, and the registry's forward `Prior` column
   has 9 against 4. A salience miss is a prior that was in the brief, was read, or was
   injected, and still did not stop the defect. Its priors are earlier ch-bsd findings,
   registry rows, `CLAUDE.md` anchors and PATTERN files. No reach route fixes them: M9's routes
   reach 0 of 7. {#h-salience}
4. **Check-gap is the largest class after novel.** The counts are 31 on ch-bsd rows, 40 of 66
   covered rows in M8 and 17 in the forward column. In each case a known lesson had no guard.
   Three separate promotion ladders exist (PATTERN, spec lesson, registry guard task), each run
   by hand. 54 of the 87 forward registry rows say `Guard: prose-only`. {#h-checkgap}
5. **Push keyed on prompt text has little measured use.** scan-prompt credits: 8 of 113
   CAUSED+INFORMED. Pushed memory deliveries touched afterwards: 5 of 3,686. 48% of delivered
   items were already held by the session. scan-prompt has been switched off for every store
   since 2026-12-02 (L423). {#h-push}
6. **Tool-keyed delivery works, and it is the one channel with both once-per-context and a
   ledger.** Instruction ledger, 2026-11-29 to 12-07: 44 injected, 153 gated, 406 suppressed
   once, 23 asked, 0 dropped for bytes. Checks ran 1,309 times at commit (126 failed) and 191
   times at merge (92 failed). {#h-units}
7. **Write-time curation exists in four places.** The feedback class map, the impression class
   map with the 50-line `IMPRESSIONS.md`, `spec-lessons.md` (10 + 8 per subject) and the
   registry's `Family` / `Prior` / `Guard` columns. Each is curated by hand, with its own cap
   and taxonomy. Always-on text is 83,673 B today. Without `OPEN.md`, which the 2026-11-24
   census did not count, it is 73,998 B, up 19% from the census's 62,087 B. ADR 0007's target is
   at most 17,849 B plus the open rows; I1.h, which shrinks it, is not built. {#h-write}

## Method and sources {#method}

- **Code read at `7d8a59c7`:** `hook_budget.py`, `recall_pack.py`, `verbs.memory_recall` /
  `_memory_recall_rows`, `verbs.scan_prompt`, `scan.py`, `instructions.py`, `compose.py`,
  `memory_index.py`, `agent_ledger.py`, `handoff.py` (recall checks), `use_observations.py`,
  `switches.py`, `primer.py`. Also the installed `.claude/settings.json` (the event and the
  command of every hook), `.claude/rmx-instructions.json` (the compiled units), and the
  `.claude/agents/*.md` `skills:` lists. {#m-code}
- **Docs:** ADR 0007 (with amendments 12 and 13), plan-32, `task-agent-start-context`, plan-10,
  plan-26, plan-34, `spec-lessons.md`, the ch-bsd overlay and core, and the explorations M4/M5/M6
  (meta-associations), M7 (prior-knowledge), M8 (registry-prior), M9 (impression-routes),
  adaptive-memory-budget, session-phased-context and handhold-outcome-experiment. {#m-docs}
- **Tallies computed here:** a parse of `OPEN.md` and `CLOSED.md` (135 BULLSHIT-level and GATE
  rows parsed; `scripts/bsd-tally.py` counts 139 and its class totals are quoted). A parse of
  `bug_registry.md`'s detail table (87 rows carry the forward `Prior` column, bug-549 to
  bug-635). Scripts are in the session scratchpad and are not committed. {#m-tallies}
- **Live files read, never written:** the dev tree's `.refmatrix/instructions/ledger.jsonl`
  (2,672 rows, 2026-11-29 to 12-07), `~/.refmatrix/switches/`, the memory dir's
  `metadata.type` counts and the byte sizes of the always-on files. {#m-live}
- **One agent's own context, n = 1:** this inventory's author is a `ch-architect` teammate. Its
  context holds the project and user `CLAUDE.md` chain, `PROJECT_PROFILE.md`, `OPEN.md`, the
  PRIMER, the bug-registry rule and `MEMORY.md`. It holds none of the three `skills:` bodies
  that its definition lists (`self-audit`, `spec-lessons`, `ch-architect-local`). Its two
  orient-first `mcp__rmx__memory_recall` calls failed with "daemon busy" after 25 s. {#m-self}

rel: evidence-for -> [[#inventory]]

## The inventory {#inventory}

### Delivery mechanisms {#mechanisms}

"Write-time?" says whether the content is curated when it is written (W), when it is rendered
(R), or only when it is read (no). Recipient: **L** = the lead's main session, **S** =
subagents, **L+S** = both. Misses quote the labelled rows; "unmeasured" means no instrument
exists. {#mechanisms-key}

| # | mechanism | written / curated (write-time?) | trigger | selection | caps (where; why) | recipient | measured misses / use |
|---|---|---|---|---|---|---|---|
| M1 | **Always-on files:** the `CLAUDE.md` chain with `@` imports of `PROJECT_PROFILE.md`, `OPEN.md` and `PRIMER.md`; `~/.claude/GMD.md` and `MEMORY-RULES.md`; `.claude/rules/bug-registry.md` (its `globs:` key is not read, so it loads at launch) | by hand. The practice stance is generated. W: only `OPEN.md`'s open-rows rule and the stance's 600 B guard | launch (native) | all of it | none enforced. ADR 0007 `#always-on` sets the targets; I1.h builds them | L+S (seen in this agent's context) | 83,673 B today with `MEMORY.md` (73,998 B without `OPEN.md`), against 62,087 B at the census. Salience misses with an injected `CLAUDE.md` prior: bug-560 (`#mcp-servers`) and bug-618 (`#test-discipline`); i1e-r1-B3 (`#no-silent-failures`, read). The no-silent-failures rule is M8's most-cited prior (7 rows, check-gap) |
| M2 | **`MEMORY.md`** (auto memory) | `memory_index.write` at save-state and the bridge (`handoff.py:481`, `:812`; `ingest_gmd.py:2603`). R: 19.3's fold tiers, one line per feedback class (26.10), one line per SA class, subject lines, type-fold routes. The hooks are hand-curated | launch (native: first 200 lines or 25 KB) | fixed order; curated rank within a class (successor above its target); subjects from compile | `MAX_INDEX_CHARS` 24,000 (`memory_index.py:97`), `MAX_LINES` 200, `MAX_LINE_CHARS` 150, `CLASS_LINE_CHARS` 300. Why: the loader cuts at 200 lines or 25 KB | L+S (seen in this agent's context) | 24,450 B. A class line shows only the top-ranked gists; the rest of the class is pull-only (`rmx memory list --type feedback`). Per-line use is unmeasured |
| M3 | **PRIMER** | `rmx primer` at SessionStart `startup|resume`. R: regenerated each time, no curation | launch (via `@` import) | top symbols by reference count | `max_tokens` 2,000 (`primer.py:90`) gives 7,873 B. L224 keeps it | L+S | unmeasured (31.5's scorer is planned, ADR 0007 `#primer`). Lines go to `import/*` and test names |
| M4 | **Session-start recall:** `memory recall --session-start --k 12 --scope both --pack` | memory rows, from the bridge | SessionStart `startup` only | newest first, 7-day window, widened when empty; `session/*` and subjects hidden; superseded rows swapped for their successors (`supersede.HOOK_CHANNELS`) | k 12; `session_start` 9,000 B (`hook_budget.py:61`), pointer lines first, then bodies while they fit | L | recency is the only relevance. 21.5 pilot: 1 of 1 CAUSED+INFORMED (too small to read) |
| M5 | **Prompt recall:** `memory recall --stdin-json --k 12 --scope both --pack` | memory rows | UserPromptSubmit (agent reports skipped, bug-475) | dense ANN (rerank by `RMX_RERANK`), round-robin across the project and global stores, supersede swap, U1 hold-out | k 12; `prompt_recall` 4,000 B, pointers only (`hook_budget.py:51`: "no 2 kB body fits") | L | M4 candidate 8: memory deliveries touched afterwards 5 of 3,686. 48% of delivered items already held ([[plan-10-injection-dedup]]). On the author's brief, recall returns M7's prior for 3 of 13 retrieval misses |
| M6 | **scan-prompt** (code, docs including rulings and registry, memories, and the STM composite every 3rd prompt) | store entities. No write-time step | UserPromptSubmit | identifiers in the prompt, then `match_concepts`, then a salience/PPR rerank; at most 5 concepts; the composite marks `rev N unchanged` | `scan_prompt` 8,488 B (= 9,500 − 512 − 500); `SECTION_BYTES` 3,000 (`scan.py:1532`); 600 tokens per concept; composite 1,200 tokens; an overflow line of 512 B | L | **Off for every store since 2026-12-02** (`~/.refmatrix/switches/scan-prompt.off`, L423). 21.5 R12: 8 of 113 CAUSED+INFORMED. M5: a popularity prior reaches 13.5% of the golds it missed |
| M7 | **Handoff after compact, clear or resume:** `recall-state --handoff` writes `handoffs/<session>.txt`; C1's pointer and read gate; `handoff remind`; recall checks (`pop-drift`) | save-state at `/save-state` and PreCompact; STM promoted at Stop. W: the save-state is written then | SessionStart `compact|clear|resume`; PreToolUse gate | the newest save-state, STM focus top 15, agents in flight, anomaly lines | `recall_state` 9,000 B; `handoff_remind` 512 B; recall checks 20 lines × 300 chars, 3 s each and 5 s in all | L | the read gate makes sure it is read. No miss class is labelled |
| M8 | **Session one-liners:** compaction nudge, curator status, the dispatcher's failure line | runtime | PostToolUse / UserPromptSubmit / SessionStart | state crossings | 512 B / 500 B | L | not measured |
| M9 | **Instruction dispatcher (T1 deny/ask, T3 inject):** `rmx rules fire --event PreToolUse|PostToolUse|SessionStart` over `.claude/rmx-instructions.json`: 40 units, 78 bindings (33 ask, 15 inject: 11 gate and 4 context, 18 check, 12 skill) | unit files (`templates/`, `.claude/triggers/`); generated, installed = generated. W: binding, fixtures, size and census are checked at compile | tool + pattern + who + where | binding match, then priority; inject once per (session, agent_id or main, unit, sha) in `stm/<session>.emitted/instructions/` | reason 600 B and checklist 2,000 B (`instructions.py:84`); `instruction_pre` 6,000 and `instruction_post` 4,000; overflow becomes a pointer line and a `dropped_bytes` row | L+S (tool hooks fire in subagents; `who` selects) | 2026-11-29 to 12-07: 44 injected, 153 gated, 406 suppressed once, 23 asked, 0 dropped. Window 1: 19 asks approved, 0 declined (POP row 1) |
| M10 | **Checks (T4):** `registry-row`, `pop-in-commit`, `open-findings` (packaged); `fixed-is-reachable`, `gmd-lint`, `impressions-cap`, `question-cell`, `no-local-mcp` (local) | unit files. W | commit, merge, release, stop | event | message 1,000 B | L+S (a `git commit` in any clone) | commit 1,309 runs, 126 failed; merge 191, 92 failed; release 14, 8 failed |
| M11 | **Path rules and the hand hooks (T2, T10):** `.claude/rules/` holds only `bug-registry.md` (it has no `paths:`) plus the packaged `stack-docker`; `adr-gate.sh` warns on a new class that matches an ADR; `grep-tool-teach` only captures | by hand; I1.f is not built | file touch (native); PostToolUse Edit/Write | path glob; class name against ADR titles | rule ≤ 4,000 B | L+S | ADR 0007 `#t2-backstop`: edits made through Bash bypass both |
| M12 | **Guardrail memories into auto mode** (`p20-0`) | `guardrails/*.md` (3 seeds). The compile runs each start; plan-34 G10 (a) adds the tombstone and supersede rules (bug-556) | SessionStart | tier | none | the permission classifier, on every call | effectiveness unmeasured (ADR 0007 `#not-memory`) |
| M13 | **Agent definition and preloads (T7):** core + stance + `skills:` (architect: `self-audit`, `spec-lessons`, `ch-architect-local`; ch-bsd: `bsd-pass`, `self-audit`, `lane-verify`, `ch-bsd-local`; builder: `dispatch-red-green`, `mutation-loop`, `self-audit`, `lane-verify`, `ch-builder-local`) | generated from templates and overlays (H1.c). W: parity gate, preload budget | agent spawn | agent type | `PRELOAD_BUDGET_BYTES` 50,000 per agent, `CELL_MAX_BYTES` 6,000 (`compose.py:50-52`); skill ≤ 20,000 B | S by type | This agent, a teammate, shows none of its 3 preloaded bodies. Teammate spawns are unprobed (I1.g S7). n = 1 |
| M14 | **The brief:** `workflow/agents/<name>.md` and the Agent prompt. `brief-gate` puts the `brief` checklist beside the first Agent call of a context (kind, where, reads, rulings, orient-first, limits); `handoff agent --event check` warns when no mod is live | the lead, by judgment. This is today's only scope-aware selection for a subagent | dispatch | the lead's choice | 40 lines (the `brief` skill) | S | ch-bsd salience misses with reach `brief`: 5. Registry: 2 salience and 5 check-gap with reach `brief`. M7's brief-literal reading: 27 of 34 rows were retrieval misses |
| M15 | **Orient-first pulls by the agent:** `rmx-master memory recall`, `context`, a registry search; `mcp__rmx__*` when the mod is live | the agent, when it remembers. The brief asks for it | the agent's own call | dense recall on its own query. Registry rows come back only from `context`, never from `memory recall` (M7's positive control) | k chosen by the agent; MCP budget 25 s | S (and L) | M7: recall finds the prior for 3 of 13. M8: 11 of 53 subagent rows are retrieval misses. This agent: 2 of 2 MCP recalls failed, daemon busy |
| M16 | **I1.g agent-start pack (planned):** the parent's PreToolUse Agent call recalls on `tool_input.prompt` (k 8, both stores, 3 s) into `spawns/`; SubagentStart delivers the units, the PRIMER head and the recall | spec approved; folded into row 7 (0.96.0, L507); no SubagentStart entry is installed | SubagentStart | brief text (dense) | `agent_start` 9,000 B; the ladder cuts recall to a pointer first | S | expected reach on M7's rows 3 of 13, by recall alone ([[exploration-prior-knowledge#recall]]). Measured 2026-11-14: 4 of 30 subagent transcripts saw any injected rmx context ([[task-agent-start-context#goal]]) |

{#mechanisms-table}

### Content pools {#pools}

| # | pool | written / curated (write-time?) | how it reaches an agent | selection | caps | recipient | measured misses |
|---|---|---|---|---|---|---|---|
| P1 | **Feedback memories** (143 files) and the **feedback class map** (12 classes) | the lead, from user corrections. W: each memory joins one class, ranked with the successor above its target; `rmx memory index --check` fails on an unclassified one ([[task-26.10-feedback-class-map]]) | M2 class line; M4 and M5; M15 pull. A rule becomes a unit later (`encoded-as`, I1.h) | rank within the class | 300-char class line; no cap on a class's size | L+S (M2), L (M4, M5) | M8: 21 memory priors (`feedback_no_silent_failures` 7, all check-gap). ch-bsd: 2 check-gap |
| P2 | **ch-bsd impressions:** `IMPRESSIONS.md` (≤ 50 lines), `IMPRESSION_ANCHORS.md` (372 lines), 86 impression memories (about 309 ledger bullets), the SA-1 to SA-10 class map | ch-bsd appends 1 to 3 bullets a run; the lead folds the oldest into a ledger memory by hand. W: the 50-line cap (check `impressions-cap` and a test); class map ranks | ch-bsd reads `IMPRESSIONS.md` at run start (its definition) and runs a recall step; everyone else gets M2's SA lines and M4/M5 | class by SA question, rank by citations | 50 lines; SA line 300 chars | ch-bsd (file); L+S (M2) | M7: 9 of 13 retrieval misses have an impression prior. M9: the SA index (869 B) reaches 8 of 13 (the lesson itself 4 to 5 of 13), and 0 of 7 salience misses. M8: 19 impression priors (`cost_measured_idle` 5). CLOSED: 311r6-r1-B2, not reached |
| P3 | **PATTERN files** (16) and **CLASS-FIX rows** | ch-bsd writes one at a mechanism's 3rd sighting (`bsd-pass` `#patterns`); its `OPEN.md` row holds the next release. W: by the threshold | `OPEN.md` row (M1); the `bsd-pass` preload; by hand in briefs | by hand | none | L+S (row), ch-bsd | ch-bsd: 7 check-gap, 1 salience (0930-B3, brief), 1 retrieval (0910-B1). Registry: `test-sized-below-its-property` is the prior of 4 check-gap rows (bug-574, -576, -577, -598); bug-597 salience (brief); bug-564 retrieval |
| P4 | **Spec lessons:** `spec-lessons.md` (`#general` 5 of 10 allowed; 6 subjects, ≤ 8 each) | the lead folds at each release from GREEN's `spec issues:` lines, ch-bsd findings caused by a spec, and `spec-gap:` rows. W ([[spec-lessons#upkeep]]) | `#general` is copied into the `spec-lessons` skill, preloaded by ch-architect (a test keeps the two equal); a subject section is read by hand when the brief names it | the brief names the subjects | 10 + 8 per subject | ch-architect | new (2026-11-30). M8: 10 spec priors. Forward registry: spec or plan priors in 5 check-gap rows (reach `brief`) and 2 salience rows (bug-605, bug-607) |
| P5 | **Bug registry** (619 rows) | builders and the lead. W: `Family`, `Prior` and `Guard` at write (L272); the T4 `registry-row` check at commit | M1's rule ("search by mechanism and family before a change"); pull only (`rmx grep`, `context`) | whatever the agent queries | none | L+S by pull | M8: 10 siblings, 8 of them made by a fix commit while the read-first rule applied; a search by file finds 3 of 10, by mechanism 6 of 10 ([[exploration-registry-prior#sibling-list]]). Forward: 3 salience (bug-573 ← 487, bug-575 ← 561, bug-634 ← 626, all read), 2 retrieval (bug-563, bug-565). Recurring after a read prior: bug-586 ← bug-098, bug-596 ← bug-574. ch-bsd: 4 salience (bug-418, bug-253, bug-387, finished bug-080) |
| P6 | **Rulings and questions:** `ledgers/rulings.md`, open questions, POP rulings | the lead, at decision time. No curation step | by hand in briefs (brief item 7); scan-prompt and `context` as doc hits | the lead's choice; term match | none | S (brief); L (scan, now off) | not labelled as a class. M4 candidate 8: ruling deliveries touched 13 of 82, the highest rate of any kind |
| P7 | **Save-states, STM and earlier ch-bsd findings** | save-state; STM promoted to a digest; reports in `workflow/bullshit/` | M7; the scan composite (off); reports by hand in briefs | newest; STM score | M7's caps | L; S by brief | ch-bsd salience misses whose prior is an earlier report's finding: 4 (h1c2-r1-B2, h1c2-c-B3 and 0900-r1-B2 by brief; 0900-r1-B1 read). The prior was in hand and the defect still shipped |

{#pools-table}

## Measured misses, in one place {#misses}

| source | rows | novel | check-gap | salience-miss | retrieval-miss | note |
|---|---|---|---|---|---|---|
| M7, closed ch-bsd rows, labellers agreed ([[exploration-prior-knowledge]]) | 37 of 51 | 4 | 13 | 7 | 13 | κ 0.62; recall on the brief finds the prior for 3 of 13 |
| `OPEN.md` + `CLOSED.md`, labelled since the columns (`bsd-tally.py`) | 87 (52 more pending M7) | 42 | 31 | 12 | 2 | salience reach: brief 5, read 7. Check-gap reach: brief 13, read 7, definition 2, injected 1, unknown 6 (this parse) |
| M8, registry rows ([[exploration-registry-prior#shares-author]]) | 204 | 138 | 40 | 15 | 11 | lead rows: 0 salience, 0 retrieval (by rule R7); subagent rows: 15 and 11 of 53 |
| Registry forward `Prior` column (bug-549 to bug-635) | 87 | 57 | 17 | 9 | 4 | salience reach: read 4, injected 3, brief 2. 54 rows say `Guard: prose-only` |

{#misses-table}

**Which kinds of context were reached and still failed (salience), over the 21 labelled
rows:** registry rows 7 (4 on ch-bsd rows, 3 forward); earlier ch-bsd report findings 4;
`CLAUDE.md` anchors 3 (bug-560 and bug-618 injected, i1e-r1-B3 read); spec or plan anchors 2;
PATTERN files 2 (0930-B3, bug-597); and one each of the self-audit skill, a project memory and
a test (bug-635). All came by brief, by a read or by injection. **Which were not reached
(retrieval):** impressions (9 of M7's 13, and 311r6-r1-B2), registry rows (M7's bug rows, plus
forward bug-563 and bug-565), PATTERN files (0910-B1, bug-564) and one `CLAUDE.md` anchor
(bug-603). {#misses-kinds}

**Push is mostly not used.** 21.5 R12: 8 of 113 scan-prompt credits CAUSED+INFORMED. M4
candidate 8: memory deliveries touched afterwards 0 of 806, 0 of 849 and 5 of 2,031 by mode.
Rulings 13 of 82 and bug rows 9 of 103 are touched more often. Plan-10's re-measure: 48% of
delivered items were already held. M5: 92.6% of what a popularity prior would add is already
held. Touches are a weak proxy for use: they undercount a rule that changes behaviour without
being opened ([[exploration-handhold-outcome-experiment#evidence]]). {#misses-push}

## What they share {#shared}

Every mechanism above is the same seven steps, each built separately: {#shared-lead}

1. **A pool of items**, each with an id, a body and some kind of label: memory rows, units,
   lessons, registry rows, rulings, PRIMER symbols, STM nodes.
2. **Curation**, done at write, at render or never.
3. **A trigger:** an event, filtered by who (main, subagent, agent type) and where.
4. **An applicability filter and a rank:** prompt terms, recency, a binding match, the lead's
   judgment, class rank.
5. **A once filter:** the units' emitted ledger, the composite's `rev N unchanged`, native
   once-per-context, or none.
6. **A pack under a byte budget:** pointer lines first, an overflow pointer to fetch the rest,
   labels by kind. `hook_budget` is already the one budget table, and `fit_blocks` /
   `clip_utf8` are shared.
7. **A delivery row**, with use derived later (21.5's join, U1's hold-out, 31.5's capture).

Three pieces are already written to be shared. `memory_index.CLASS_MAPS` is a kind-keyed table
("a third kind is a row here, never a second reader"). The pointer form "gist + the command that
fetches it" is used by recall hook lines, `MEMORY.md` routes, overflow lines, unit pointer lines
and M9's SA lines. `jsonl_ledger` backs the handoff, agent and instruction ledgers.
{#shared-reuse}

## Where they diverge {#divergences}

| dimension | the variants today |
|---|---|
| pool home | store rows (memories, docs, code); repo files (units, `spec-lessons.md`, `IMPRESSIONS.md`, registry, rulings, PATTERN files); user-home files (`MEMORY.md`, class maps, the memory dir); runtime files (STM, handoffs, ledgers) |
| applicability key | prompt text (M5, M6); recency (M4); tool + pattern + who (M9); event only (M1 to M3, M10); agent type (M13); the lead's judgment (M14); the agent's own query (M15); brief text (M16); file path (M11) |
| scope taxonomy | 12 feedback classes; SA-1 to SA-10 plus `other:*` (impressions); 6 spec-lesson subjects; 10 registry families; the census ids R001 to R205 (units); compile subjects (about 40). None maps to another |
| cap unit | lines (`IMPRESSIONS.md` 50, `MEMORY.md` 200, brief 40); chars (24,000, 150, 300); bytes (channels, units, preloads); tokens (scan 600 / 1,200, PRIMER 2,000); counts (k 12 / 8, 5 concepts, lessons 10 / 8, top-5 per class, 12 agents) |
| where the cap bites | write (the impressions check, the spec-lesson fold, the class-map check, unit size at compile, the preload budget at render); render (`MEMORY.md` fold tiers); read (every channel packer, supersede substitution) |
| once / dedupe | unit ledger keyed by agent_id; composite revision marker; native once (rules, preloads); none for memories (plan-10's names-only dedupe is not built) |
| ledger | `recall-events` (store entities); instruction ledger; handoff ledger; `agents/launches.jsonl`; capture records and use observations; `query.log` |
| recipient | lead only (M4 to M8); both (M1 to M3, M9 to M11); subagent only (M13 to M16) |
| promotion | PATTERN at the 3rd sighting, then a CLASS-FIX row; a spec lesson seen in 2 subjects moves to `#general`; a 2nd `prose-only` row in a family opens a guard task; a guardrail memory compiles into auto mode; feedback becomes a unit by hand (I1.h); STM becomes a digest automatically |
| retirement | supersede edges, swapped at read on push channels only (`supersede.live_rows`); impressions folded into a ledger memory by hand; `MEMORY.md` render folds; `memory forget`, which does not persist (plan-34 G1) |

{#divergences-table}

**The one that matters most:** the content that would have prevented a subagent's defect is
scoped by **what the subagent is about to change**: its files, its code area, its mechanism.
Only the brief uses that key, and only by the lead's hand. Every automatic channel keys on prompt
text, recency, tool pattern or agent type. The 5 scope taxonomies are 5 partial answers to "which
area is this work in", and none of them can be computed from a brief. {#divergence-scope}

## Candidate unifying shapes {#candidates}

The three shapes compose: shape 1 is the data model, shape 2 the read path, shape 3 the write
path. Each lists what it would replace. {#candidates-lead}

### Shape 1: one pool of typed context items {#shape-pool}

Every applicable piece of context carries one header, wherever its file lives: a feedback rule,
an impression lesson, a spec lesson, a registry lesson, a PATTERN class fix, a ruling, a unit, a
project fact. {#shape-pool-lead}

- **Header:** `kind`; `form` (rule | lesson | procedure | fact); `scope` (code areas from **one**
  vocabulary, file globs, roles, events); `strength` (times seen, with the sighting ids);
  `status` (live | superseded | retracted | `encoded-as <unit>` | history); `gist` (one imperative
  line, "a change that does X → do Y", ≤ 160 B); `guard` (a unit or test id, or `prose-only`).
- **Storage stays where its owner keeps it.** Rules stay repo files (ADR 0007 `#not-memory`);
  memories stay in the memory dir. The bridge and ingest index the header as fields, so one
  query selects across kinds.
- **The class maps become views** over `scope` and class. The registry's `Family` / `Prior` /
  `Guard` columns are already a partial header (M8 `#forward`).
- **Replaces:** the 5 taxonomies, by one scope vocabulary (for example registry families and
  spec subjects merged into code areas), with the SA rubric kept as a second axis.
  `IMPRESSIONS.md` and `IMPRESSION_ANCHORS.md` become a view of the live impression items.
  `spec-lessons.md`'s sections become a view. `memory_index`'s per-kind line renderers become one
  renderer over the header.
- **Cost:** a header backfill over 525 memory files, about 376 impression lessons, the spec
  lessons, 16 PATTERN files and the registry rows. The rubric (R1 to R11) and the M9 lesson map
  (`classes-lessons.jsonl`) are its starting data.

{#shape-pool-body}

### Shape 2: one selection step, by event, who, scope and relevance {#shape-select}

`select(event, who, cue)` returns one labelled pack, and every push channel calls it. The cue is
the prompt text, or the brief text plus its named files plus the clone's diff, or the tool and
its arguments, or the touched path. Scope is derived from the cue: files give areas, the agent
type gives the role. {#shape-select-lead}

- **Order in the pack:** (1) enforcement fires as today (deny, ask, gate: ADR 0007's first
  preference, unchanged). (2) The imperative gists of live lessons whose scope meets the cue's
  scope, ranked by strength. This is M9's R3 shape (869 B reached 8 of 13), keyed by scope
  instead of by SA class only. (3) Relevance recall for knowledge (dense or PPR). (4) A pointer
  line for the rest.
- **One once-ledger:** 10.3's `stm/<session>.emitted/`, keyed (session, agent_id, item, sha) as
  units are today, extended to every item. A memory already in `MEMORY.md`, the session recall
  or the brief is then not sent again (plan-10's 48%).
- **One delivery-row schema** (the instruction ledger's, with `unit` widened to `item`), so
  `rmx review context` (I1.i) reads one ledger.
- **Replaces:** 4 packers (`recall_pack.pack`, scan's bundle packer, `instructions.pack`, I1.g's
  three-block builder); the per-channel `k`, `max_concepts` and section caps (one ladder from
  `hook_budget`); the split between `recall-events`, the instruction ledger and the capture
  records.
- **First slice:** I1.g, re-specced. The cue becomes the brief plus its named files, not the
  brief text alone, and a scoped-lesson block goes before the recall. Subagents are where M8
  puts every delivery miss, and today nothing is pushed to them. The lead's prompt half waits on
  L423's comparison, since scan-prompt is off.

{#shape-select-body}

### Shape 3: write-time management {#shape-write}

The pool is curated when it is written, and a budget is an invariant of the pool, not a cut at
read time. Every write path runs one curator step: a memory add or bridge, a ch-bsd report, a
registry row, GREEN's `spec issues:` line, an L-row. {#shape-write-lead}

1. **Classify:** kind, form, scope.
2. **Match:** the same mechanism raises the strength of the existing item instead of adding a
   new one. M8: siblings share a mechanism, not a file. A search by mechanism finds 6 of 10
   siblings, by file 3 of 10.
3. **Fold and resolve:** an amendment folds into its target and a supersede moves the old item
   to history with a trajectory line (plan-34 [[plan-34-negation#g6]], [[plan-34-negation#g7]]).
   A contradiction is resolved at write ([[plan-34-negation#g3-split]]).
4. **Promote on thresholds, the same for every kind:** seen twice, a scoped lesson; seen three
   times, or a check-gap, a class fix and then a unit with `encoded-as`. The prose then leaves
   always-on text (ADR 0007 `#pointers`).
5. **Retire:** superseded, encoded or retracted items go to history. A rule is never pruned at
   read time.
6. **Budget as an invariant:** a scope or class holds at most N live gists. Adding one past N
   forces a fold, as `IMPRESSIONS.md`'s 50-line check and spec-lessons' 10 + 8 do today, but
   for every kind. Read-time caps then become a rarely hit backstop.

**Replaces:** the `IMPRESSIONS.md` hand fold; the spec-lesson release fold (it becomes the
curator's promote); `MEMORY.md`'s fold tiers as the overflow mechanism (the 24,000-char cap
stays as a backstop); supersede substitution on push (`supersede.live_rows`) by G7's history
move; the 3 promotion ladders, by one ladder. Plan-34's curator (G6) is this step's fold half.
{#shape-write-replaces}

### Recommendation {#recommendation}

**Shapes 3 and 1 first, then shape 2's agent-start slice.** {#recommendation-lead}

- **Why write first:** the two volume problems are write problems. Always-on text grew 19% in
  13 days, like for like, against a target about a quarter of its size. Salience misses are priors the agent already
  had, competing with everything else it had. Check-gap, the largest class after novel, is a
  promotion problem: the lesson existed and nothing turned it into a guard.
- **Start where curation already happens by hand:** the impression, spec-lesson, registry and
  PATTERN pools become one `lesson` kind with scope, strength and guard, and one promotion
  ladder. The tool-keyed units (M9, M10) already work: keep them as the target that lessons are
  promoted into, not a thing to rebuild.
- **Then I1.g with a scoped-lesson block,** measured first in the M9 style. Replay M7's and M8's
  subagent rows: does a scope-keyed gist block reach their priors at the bytes it costs?
- **Salience gets no delivery fix in this plan.** M9 shows reach routes do not touch it. Its
  levers are promotion to a check, fewer and sharper items, and the gist placed at the action.
  Only promotion to a check has evidence: the T4 checks fail, and so catch, 126 times in 1,309
  commit runs.

{#recommendation-body}

## Constraints any design keeps {#constraints}

These come from ADR 0007 and the project rules; a plan that breaks one needs an ADR amendment.
{#constraints-lead}

- Enforce, then inject at the trigger, then one always-on line. Recall is never the only
  delivery of a rule (ADR 0007 `#principle`).
- Rules live in repo files, not in the memory partition, so a deny works with no store and no
  daemon (ADR 0007 `#not-memory`).
- Once per context, keyed by agent_id: a subagent never inherits the lead's entries. When in
  doubt, deliver again (ADR 0007 `#once`).
- Every delivery writes a row; no prompt text goes in a ledger (ADR 0007 `#ledger-row`).
- Each hook command stays under 9,500 B, most important first, labelled by kind (`hook_budget`;
  [[feedback_injection_presentation_rules]]).
- Subagents are read-only on live stores, so the curator's writes are the lead's, the bridge's or
  the daemon's, announced and backed up.
- No silent failures on memory paths: a skipped or folded item is counted and named.
- The mod is a second transport for the same selection, not a second design (ADR 0007 `#split`).

{#constraints-body}

## Questions for the plan {#questions}

1. **One scope vocabulary:** merge registry families and spec subjects into code areas, or
   derive scope from file globs only? A brief's named files must map to it mechanically.
2. **Where the header lives:** in each file's frontmatter, or in a sidecar index the bridge
   builds?
3. **Who runs the curator:** the lead at write time, a daemon pass after the bridge, or the
   release step? Subagents cannot write to live stores.
4. **Thresholds:** 2 and 3 sightings? Does a promotion to a unit need the user's go, as a
   window-1 ask did?
5. **The prompt channel:** does scan-prompt return after L423's comparison? The lead's half of
   shape 2 depends on it.
6. **I1.g:** re-spec now with a scoped-lesson block, or ship as approved and add the block
   later? It is folded into row 7 (0.96.0).
7. **Overlap with queued work:** plan-34 (G6, G7, G3) is shape 3's fold half; plan-10's 10.3
   emitted dir is shape 2's once-ledger; 26.9 (an impression pattern layer, pending) and I1.h
   (the always-on shrink) are inside shapes 1 and 3; I1.i reads shape 2's ledger. The plan
   should absorb or sequence each.
8. **Teammate preloads:** this agent saw none of its 3 `skills:` bodies. Is that the teammate
   spawn path (I1.g S7), and does it hold for every teammate dispatch?

{#questions-list}

## Limits {#limits}

- The miss tallies are labels from M7, M8 and the ledgers' own columns. Their κ is 0.52 to
  0.62, and "reached" is not "read".
- The ledger read covers 8 days of the dev tree only. Use is measured by touches, which
  undercount a rule that changes behaviour without being opened.
- The I1 and H1 task specs were read through ADR 0007, which records their decisions, and the
  POP's plan-32 row. Only `task-agent-start-context` was read in full.
- Two observations come from this agent's own context (n = 1): the missing preloads and the
  failed recalls.
- Fleet stores, the hub and transcripts were not read.

{#limits-list}
