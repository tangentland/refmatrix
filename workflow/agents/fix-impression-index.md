---
gmd: "0.1"
id: agent-brief-fix-impression-index
title: "Brief: MEMORY.md renders one line per impression class from a curated class map (M9 R3, Q95 = a, L266), small fix"
tags: [agent-brief, small-fix, memory-index, impressions, ch-bsd]
metadata:
  node_type: brief
  created: 2026-11-25
---

# Impression class lines in the memory index {#root}

rel: implements -> [[agent-brief-m9-impression-routes#part-a]]
rel: derives-from -> [[exploration-impression-routes]]

**Why.** M9 (L266): agents load `MEMORY.md` at start, and today it folds all ch-bsd impressions
into one line, so none reaches an author. Eight class lines (one per self-audit question, each
naming its top lessons) reached 8 of 13 of M7's retrieval misses at 869 B; naming the lesson
itself (a ledger bullet's anchor, not the ledger) closes most of the rest. {#why}

## The change {#change}

1. **A curated class map** in the memory dir, written and maintained by the lead (agents never
   write the memory dir; your tests use a fixture dir): one GMD file, e.g.
   `impressions/impression-classes.md`, one `## <class> {#<class-slug>}` section per class
   (SA-1 … SA-8 by their `workflow/SELF_AUDIT.md` titles, plus `other:*` classes), each a list
   of up to five lessons, each a list item holding a wikilink to the lesson (an impression id,
   or a ledger id plus its `#imp-…` anchor) followed by ` — <gist>`. Read `memory_index.collect`, the bridge (`ingest_gmd`) and `memory_layout` first and
   choose the file's name, folder and frontmatter so that: it is not counted as an impression
   memory, the bridge ingests it cleanly (it should be recallable: frontmatter type `reference`
   is the likely fit), and `rmx memory organise` leaves it where it is. Say what you chose and why.
2. **The renderer** (`_render_entries` and `_render_organised`, "Rule 2: the pointer classes"):
   when the map exists and parses, the single `ch-bsd impressions (N)` line is replaced by one
   line per class, in the map's order: `- [ch-bsd: <class title>](<map path>#<slug>) — <gist>;
   <gist>; …` with the lessons' ids, cut to the existing per-line and char budgets (drop the
   lowest-ranked lesson first, never the class line). A missing map renders today's line
   byte-identically. An unparseable map renders today's line and says why once on stderr (no
   silent fallback: `CLAUDE.md` `#no-silent-failures`). `_named_count` and its `_IMPS_RE` still
   count every impression the index names (task 26.1 AC-6), so no refusal fires.
3. The total stays inside `MAX_LINES` and `MAX_INDEX_CHARS`; measure the real dir's render
   before and after (read-only: render to stdout, never `write`).

4. **Amendment (2026-11-25, the user: "can we just truncate the gists"):** a class line
   renders each lesson as its gist cut at a word boundary with `…`, plus its id (in parentheses
   or as the link target, whichever is smaller). Budget order: shorten every gist on the line
   (floor about 30 characters) before dropping the lowest-ranked lesson; never drop the class
   line. M9: full gists 2,585 B, gist plus id 4,274 B for the eight SA lines, so about 40-50
   characters per gist fits under 4,000 B. The fixture follows
   `workflow/measurements/impression-routes-2026-11-25/classes-lessons.jsonl`'s shape.
5. **Truncation is marked** (the user, 2026-11-25): a cut gist ends with `…` after its last whole
   word; a gist that fits carries no `…` (a source gist ending in `…`/`...` is normalised on
   read); dropped lessons show as `(+N more)` linking to the class section. Each is tested and
   each has a mutation (no marker; marker on a fitting gist; wrong N).

{#change-list}

## How {#how}

Small-fix path: one agent, tests seen failing first (E lines), extending
`tests/test_memory_index.py` / `test_memory_index_layout.py` / `test_memory_index_char_budget.py`
(parametrize; no new file). Cases: map present → class lines in order with gists and ids; a
bullet anchor id renders; budget pressure drops lessons not classes; missing map → byte-identical
to today; unparseable map → today's line plus one stderr line; named count unchanged; an
organised and a flat dir. Mutations on the `src/` change (drop the map read; render the ledger
not the anchor; drop the stderr line; break the budget cut), each restored in its own command,
`__pycache__` cleared. Verify on a lane: the three index test files, every importer of
`memory_index`, and the repo guards. Work in `/Volumes/littlebig/refmatrix-impidx`, branch
`impression-class-index` from the dev tree's `master`. Never touch the dev tree or the live
memory dir, never push, read-only on every live store; orient first (your overlay). Report: shas,
E lines, lane counts, the mutation table, and the before/after render size of the real dir.
{#how-body}
