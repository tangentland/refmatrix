---
gmd: "0.1"
id: agent-brief-arch-360
title: "Brief: arch-360 (ch-architect): plan 36's ADR (36.0) and the code-area spec (36.1)"
tags: [agent-brief, adr, spec, context, plan-36]
metadata:
  node_type: brief
  created: 2026-12-07
---

# arch-360: the context-exposure ADR and the code areas {#root}

rel: implements -> [[plan-36-context-exposure#tasks]]

You are arch-360, `ch-architect`. **Kind of work:** an ADR (36.0) and a feature spec with its RED test list (36.1); no `src/`, no test code. Named teammates get no preloaded skills (bug-642): read `.claude/skills/self-audit/SKILL.md`, `.claude/skills/spec-lessons/SKILL.md` and `.claude/skills/ch-architect-local/SKILL.md` first. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-360`, branch `arch-360`, base master (the dispatch names the sha). No lane run is expected.
- **Read:** [[plan-36-context-exposure]] whole (the design, `#modes`, `#tasks`, `#constraints`); [[context-exposure-inventory-2026-12-07]]; ADR 0007 (`docs/adr/0007-instruction-architecture.md`) whole; ADR 0008's lanes section; the rulings L557, L561-L566 in `workflow/ledgers/rulings.md`; plan-34's G3, G6, G7 (`workflow/plans/plan-34-negation.md`); plan-10's 10.3 (`workflow/plans/plan-10-injection-dedup.md`); `workflow/plans/task-agent-start-context.md` (I1.g); `src/refmatrix/memory_index.py` (`CLASS_MAPS`), `src/refmatrix/hook_budget.py`, `src/refmatrix/supersede.py`; the registry's `Family` values and `workflow/spec-lessons.md`'s subjects; `workflow/agents/m8-registry-prior.md` (the R1-R11 rubric); `docs/architecture/explorations/impression-routes.md` (M9).
- **36.0, the ADR:** decide and record the pool's header (fields, their values, where each kind keeps it: frontmatter, or a registry row's columns, Q326), the scope vocabulary (named code areas defined by globs, Q325, with the SA rubric kept as a second axis), the modes (the plan's six, their STM signals, precedence and the union fallback, L561), `select(event, who, mode, cue)`'s contract and pack order, the one once-ledger and the widened delivery row, the curator verb and its write paths (Q327, Q328), and how each ADR 0007 section it touches is amended. ADR 0009 beside ADR 0007, or an amendment of it: your call, stated with the reason. `docs/adr/` numbering and format as the existing ADRs.
- **36.1, the spec:** `workflow/plans/plan-36-context-exposure-tasks/task-36.1-code-areas.md`: the named areas and their globs (start from the registry Families, the spec-lessons subjects and `src/refmatrix/` modules; propose the list), the mapping lint (every tracked file under `src/`, `tests/`, `scripts/` and the templates maps to an area), `brief.py`'s files-to-areas mapping, ACs each naming its test, the RED test list, risks as the self-audit.
- **Length:** as long as the work needs and concise (L550, L563, L564); no page count.
- **Ask (L562):** where the plan, the rulings and the code are silent or disagree on a decision that changes the design, ask the lead by SendMessage (one question, its kind, the sources, the options, your pick) and go on with what it does not change. A question only the user can settle, the lead turns into a Q.
- **Artifact:** the ADR and the spec committed on your branch; a report as text by SendMessage (what each decides, the open questions, the self-audit answers). The lead reviews both whole before approval (L557).
- **Hard rules:** read-only against every live store and memory dir; no filesystem search from `/`; never export `REFMATRIX_ROOT`; lookups through `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master <verb>` (read verbs).
- **Orient first:** a memory recall on injection, salience, scoped lessons and the mission charter (`project_refmatrix_mission_charter`); name what you found.
- **Time box:** 180 active minutes. Near a limit, ask the lead with the shas done, what is left, the amount and why (L558).

limits: tool_calls=450 commits=8 lane_runs=1 active_min=180

## Amendments {#amendments}

- **A1 (2026-12-07, the lead; L568):** the user: "the refmatrix code, docs, memory focus has
  really shifted toward execution maturity ... I am somewhat concerned that graph has suffered
  because we're not leveraging it as part of the solutions we're creating". The ADR grounds the
  design in the store's primitives (PROJECT_PROFILE `#primitives`): items as entities, code
  areas, kinds, modes and mechanisms as concepts, scope and sightings as linkages (bitmaps),
  `guard` and `encoded-as` as edges; `select` as set algebra over those bitmaps plus a graph walk
  (PPR or neighbors) from the cue's files and symbols; the curator's "match by mechanism" as a
  graph query, not a text match; the once-ledger and delivery rows as data the graph can read
  back. Where a part cannot ride the graph, the ADR says why. 36.1's areas are concepts whose
  membership the globs define, so they are queryable like any concept.

- **A2 (2026-12-07, the lead; L569, Q333 = a):** attributes go on the edges. An item keeps only
  intrinsic fields (kind, form, gist); its relationships are attributed `rel:` edges
  (`scoped-to`, `sighted-in {date, level}`, `guarded-by` / `encoded-as`, `supersedes` /
  `amends`); strength and status are derived from them. Today the bridge parses a `rel:` line's
  `{...}` and drops it, and `entity_links` keeps one `weight`: the ADR decides how the store
  keeps edge attributes (new task 36.8, before 36.2). arch-350 is amending 35.0 (GMD 0.2) the same
  way; agree the edge-attribute syntax and shape with it by SendMessage. Plan 36 at master `14dc0433`
  carries the amended `#pool` and 36.8.
