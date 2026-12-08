---
gmd: "0.1"
id: agent-brief-arch-0009a
title: "Brief: arch-0009a (ch-architect): amend ADR 0009 for typed scopes, applies-when and write-time fingerprints on every memory and lesson (L581, L582, L584, L585)"
tags: [agent-brief, adr, context, plan-36]
metadata:
  node_type: brief
  created: 2026-12-07
---

# arch-0009a: ADR 0009's scope amendment {#root}

rel: implements -> [[plan-of-plans#queue]]

You are arch-0009a, `ch-architect`. **Kind of work:** an ADR amendment (no `src/`, no test).
First read `.claude/skills/spec-lessons/SKILL.md`, `.claude/skills/self-audit/SKILL.md` and
`.claude/skills/ch-architect-local/SKILL.md`. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-0009a`, branch `arch-0009a`, base master
  (the dispatch names the sha). No lane run.
- **The rulings, each read whole in `workflow/ledgers/rulings.md`:** L581 (every memory and
  lesson, of every kind, carries writer-set `scoped-to` and an `applies-when` action facet;
  `select` matches the action at the tool call), L582 (one typed scope from a closed topic list:
  `code:` with a qualname, `process:`, `mechanism:`, `action:`, `behavior:`, `other:` counted and
  promoted by the curator, never coined by a writer), L584 (the code locator's layers), L585
  (each typed scope records a fingerprint at write time; the curator flags drift), and L576 (a
  mode reorders kinds, never excludes), L572 (the three facets), L574/L575 (edge attributes).
- **Inputs:** ADR 0009 (`docs/adr/0009-context-pool-and-selection.md`) and 36.1's approved spec;
  rep-365's replay `workflow/measurements/plan36-replay-2026-12-07.md` (`#misses`, `#ranking`:
  no single order clears the bar, strength and BM25 reach disjoint rows, the post-hoc split
  block 19/46, tags inferred for the task too broad); meas-loc's report
  `workflow/measurements/locator-forms-2026-12-07.md` (`#for-bug-site`) for the `code:` layers.
- **The amendment defines:** the topic list's seed values per kind and where they come from
  (Family, the SA questions, the process docs' anchors, tool names and call shapes, the
  behaviors the impression classes name); the promotion rule from `other:`; the fingerprint per
  kind and when it is recorded; the drift flag and who acts on it; how `select` reads the task
  side (the live action and process are known exactly at the tool call; mechanism is not);
  how existing memories get scopes (a curator backfill, its review, its cost); the memory
  frontmatter fields (the lead edits `~/.claude/MEMORY-RULES.md` after approval); what 36.1's
  spec and plan 36's later tasks change. Anything only the user can settle is a question with
  options and your pick.
- **Artifact:** ADR 0009 amended under a dated `#amend-scope` section (status Proposed for the
  amendment), 36.1's spec amended where it must be, questions listed; commit on your branch;
  report as text by SendMessage.
- **Ask (L562):** where the rulings and the inputs are silent or disagree on a choice that
  changes the design, ask the lead by SendMessage with the options and your pick.
- **Hard rules:** read-only against every live store and memory dir; no filesystem search from
  `/`; never export `REFMATRIX_ROOT`; lookups through
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master <verb>`. Anything run in the
  background is polled inside your turn (bug-487).
- **Orient first:** a memory recall on context exposure, scope facets and staleness (helix);
  name what you found.
- **Time box:** 180 active minutes. Near a limit, ask the lead with the shas done, what is
  left, the amount and why (L558).

limits: tool_calls=500 commits=12 lane_runs=1 active_min=180

## Amendments {#amendments}

- **A1 (2026-12-07, the lead, at dispatch; the user's "make sure that is token conservative"
  for meas-loc, applied here too):** read only the rows and sections you need (`grep` the
  L-rows the brief names in `rulings.md`; the anchors named in rep-365's replay and meas-loc's
  report; ADR 0009 and 36.1's spec whole, as they are the documents you amend); each command
  prints at most ~20 lines; no `git log -p`; recall at `--k 5`; no subagents; write the
  amendment once, then edit it in place.
- **Input settled since the brief:** meas-loc merged 2026-12-07: the `code:` layers are the
  literal, then the structural address; fingerprints at most a scored candidate; no
  `git log -L`; no MinHash sibling finder (`locator-forms-2026-12-07#for-bug-site`).
- **A2 (ask: gap; the `code:` target form):** (a), `[[code:<path>::<qualname>]]` resolved by
  the bridge to the code entity `<path>::<qualname>` (the form ingest already names functions
  by), as 35.0 resolves `[[commit:<sha>]]`; unresolved targets counted and printed. When the
  target no longer resolves at HEAD, the re-find is meas-loc's: the literal, then the
  structural address; a literal miss is the drift flag. This is also how `rel: implements`
  reaches code: today a memory's `rel:` to a function lands on a bare-name concept (bug-659's
  mechanism).
- **A3 (ask: gap; where the machinery lands):** (a), a new task 36.9 after 36.1 and 36.8,
  before 36.2; 36.1 changes only its merge table, D9's one reuse line and its header.
- **A4 (ask: gap; one typed scope per item):** (a), one scheme, one or more typed anchors per
  item (L582's plural).
- **A5 (ask: gap; ADR 0009's `family` and `question` fields):** (a), retired into
  `mechanism:` scoped-to edges; the registry's Family column and OPEN.md's question column
  stay as written and are read as those edges.
- **A6 (ask: gap; fingerprint storage):** (a), every typed edge carries `at=<sha>` plus the
  per-type `fp=` L585 defines. For `code:` the fp is the literal and the structural address
  meas-loc kept, not a winnowed or MinHash fingerprint (L3 at most a scored candidate).
- **A7 (2026-12-07, the lead, the user's "send both"; memory types beyond bugs):** a `code:`
  scope on any memory type (feedback, project, impression, reference) takes the same target,
  re-find and drift flag as a bug site. Memories rarely cite lines (30 of 465 non-session
  memories cite a `path:line`; about 260 name a symbol or file), so the writer records the
  qualname and the literal at write time, with `at=<sha>`; non-Python files have no
  structural address, only the literal. `process:` needs no re-find (GMD anchors are stable),
  only L585's section hash; `action:`, `behavior:` and `mechanism:` have no location.
- **A8 (2026-12-07, the lead, the user's "send both"; a proposal for the user to rule on, so a
  question in your list with options and your pick):** code files carry a header comment block
  of outbound `rel:` edges (`# rel: implements -> [[adr-0009#amend-scope]]`), so a module says
  which spec, ADR or ruling it implements, walkable both ways; no `id` or per-function anchors
  in code (path and qualname already identify). Costs: ingest parses `rel:` from Python and
  shell comments, a lint checks targets, and a stale `implements` takes the same drift flag.
  No code file carries a `rel:` line today.
- **A9 (2026-12-07, the user: "make sure the header block is compact and doesn't start at line
  1"; amends A8's proposal):** the block is contiguous `# rel: <verb> -> [[target]]` lines,
  one edge per line, no banner, no blank lines, no prose. It never starts at line 1: it goes
  after the shebang and encoding lines and, in Python, after the module docstring, before the
  first import, so the shebang, the docstring and tools that read a file's first lines are
  untouched.
- **A10 (2026-12-07, the lead's review of `9a5578ec`; A2-A9 reached it after it finished):**
  (1) `at` is the repo's HEAD when the item was written, never the curator's run time: S3 and
  S7 have the curator write `at` and `fp` later, so a change between write and curation is
  invisible. The write path stamps `at` (and a `code:` site's `literal`, computed by
  `bug-site.py`, not by hand, L584), or the curator derives `at` from the item's write time
  (`git rev-list -1 --before=<written> master`), and says which. (2) A7: state that a
  non-Python `code:` site has the literal only. (3) A8 and A9 become S10 Q7, with A9's shape
  and place. (4) Q1, Q2 and Q6 were answered by the lead (A2, A4, A5): mark them answered in
  S10, so the user's open list is Q3, Q4, Q5, Q7.
