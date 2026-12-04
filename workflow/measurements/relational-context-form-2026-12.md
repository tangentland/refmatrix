---
gmd: "0.1"
id: relational-context-form-2026-12
title: "Relational context form: labeled sparse rows match prose on accuracy at 39% of its bytes; prose loses on its own call labels"
tags: [measurement, context, format, injection]
metadata:
  node_type: measurement
  created: 2026-12-04
---

# Relational context form, 2026-12-04 (POP row 1y) {#root}

rel: implements -> [[plan-of-plans#queue]]
rel: derives-from -> [[ledger-rulings#rulings]]
rel: specified-by -> [[agent-brief-perf-relform]]
rel: evidence-for -> [[task-24.6-context-and-observation]]

**Recommendation: S, labeled sparse rows, for 24.6's relational block.** Over 5 real subgraphs
(15 to 28 entities), 8 relational questions each, 30 readers (Opus and Sonnet, effort low):
S answered 79 of 80, the dense grid G 79 of 80, the current prose P 73 of 80. On the 68 answers
per form that all three forms carry and P labels correctly, the three tie at 67 of 68. S costs
17,475 bytes against P's 44,448 (39%). With the same subgraph and model, a P reader used
12,979 to 13,541 more tokens than an S reader (about 2,700 per subgraph). Accuracy per 1,000
rendering tokens: S 0.66, G 0.60, P 0.24. G matched S here (at most 10 columns) and costs 9%
more bytes; it is not worth its width. P's 6 extra misses come from two defects of the
current renderer ([[#defects]]), not from prose as such. {#lead}

## Result {#result}

| form | model | right / asked | parity set | rendering bytes (5 subgraphs) | P - S tokens, measured | accuracy per 1,000 tokens |
|---|---|---|---|---|---|---|
| P | opus | 38 / 40 | 34 / 34 | 44,448 | +13,541 | 0.25 |
| P | sonnet | 35 / 40 | 33 / 34 | 44,448 | +12,979 | 0.23 |
| S | opus | 40 / 40 | 34 / 34 | 17,475 | 0 | 0.66 |
| S | sonnet | 39 / 40 | 33 / 34 | 17,475 | 0 | 0.65 |
| G | opus | 40 / 40 | 34 / 34 | 19,016 | +568 | 0.61 |
| G | sonnet | 39 / 40 | 33 / 34 | 19,016 | -340 | 0.60 |

The parity set leaves out the 4 direction questions (P's labels read the other way,
[[#defects]] D1) and the 2 questions on a content hit's file (P prints none, D2). Accuracy per
1,000 tokens uses the one-slope token fit ([[#tokens]]); the per-form fit gives P 0.27, S 1.28,
G 1.19, the same order. {#result-table}

| question kind | P | S | G |
|---|---|---|---|
| membership | 12/12 | 12/12 | 12/12 |
| count | 15/16 | 15/16 | 15/16 |
| two-hop (through a file or a row's own `rel:` edges) | 24/26 | 26/26 | 26/26 |
| typed (a GMD verb) | 10/10 | 10/10 | 10/10 |
| location (an edge's line) | 6/6 | 6/6 | 6/6 |
| negative (a row in another column) | 4/4 | 4/4 | 4/4 |
| multi (a row in two columns) | 2/2 | 2/2 | 2/2 |
| direction (caller or callee, asked by meaning) | 0/4 | 4/4 | 4/4 |

{#by-kind}

| subgraph | entities | P bytes | S bytes | G bytes | P opus / sonnet | S opus / sonnet | G opus / sonnet |
|---|---|---|---|---|---|---|---|
| s1 hub function (`build_context`) | 28 | 6,888 | 3,718 | 3,950 | 7 / 7 | 8 / 7 | 8 / 7 |
| s2 memory with `rel:` edges (`feedback_store_calls_via_daemon`) | 18 | 17,676 | 3,555 | 4,045 | 8 / 8 | 8 / 8 | 8 / 8 |
| s3 a bug's files (`bug-098`) | 15 | 3,199 | 2,383 | 2,488 | 8 / 6 | 8 / 8 | 8 / 8 |
| s4 a doc section's links (ADR 0007 `#amendments`) | 26 | 9,813 | 4,207 | 4,587 | 8 / 8 | 8 / 8 | 8 / 8 |
| s5 mixed (`require_daemon`) | 28 | 6,872 | 3,612 | 3,946 | 7 / 6 | 8 / 8 | 8 / 8 |

{#by-subgraph}

## Errors {#errors}

Nine wrong answers of 240. Error kinds: missed row 3 (P 1, S 1, G 1), wrong column 4 (all P,
all direction), invented 1 (P), no answer 1 (P). No reader of S or G invented an edge or read a
wrong column. {#error-kinds}

- **Direction, P, 4 of 4 (both models, s1 and s5).** Asked for `build_context`'s callees,
  both P readers listed the 23 tests under `CALLS (calls)`; asked how many entities call
  `require_daemon`, both answered 4 (the `CALLED BY` group) against 14. They read the label as
  written; the label is wrong (D1). S and G readers, whose legend says `cr = calls the anchor`,
  answered all four right.
- **A content hit's file, P sonnet, 2 (s3 q4, q7).** P prints no location for a non-code
  content hit (D2); one reader said the rendering does not say (null), one missed the `#b-1`
  section that shares its doc's file. P opus inferred both from the names.
- **Count, P sonnet, 1 (s5 q8):** 9 concepts against 8 (one `mentions` row is a doc).
- **Count, S and G sonnet, 1 each (s1 q6):** 26 distinct entities against 28, though S numbers
  its rows `#1` to `#28`; the two `def` rows (the anchor's definition sites) were possibly left
  out as "the anchor itself".

{#wrong-answers}

## Tokens {#tokens}

Bytes are exact. Tokens are measured from the readers: each reader's whole-run
`subagent_tokens` (its system context, about 82,000 tokens, plus the prompt and its answer).
The same subgraph and model read in two forms cancels everything but the rendering and the
answer's own variance (a few hundred tokens): P minus S is +1,467 to +6,364 per subgraph
except s3 (+1,436 opus, -74 sonnet, where P is only 816 bytes larger), +12,979 to +13,541 over
all five. G minus S is -554 to +539 per subgraph, noise around its 1,541 extra bytes. {#token-diffs}

A least-squares line over the 30 readers gives 0.431 tokens per prompt byte (r2 0.941), so
P's 44,448 bytes are about 19,150 tokens and S's 17,475 about 7,530. A per-form fit with one
intercept gives 0.383 for P and 0.22 for S and G (r2 0.961; the S and G byte range is narrow,
so their slopes are loose): P 17,043, S 3,861, G 4,155. The direct P - S difference,
13,000 to 13,500 tokens for 26,973 bytes, is 0.48 to 0.50 tokens per byte. {#token-fit}

The product's `estimate_tokens` (chars / 4, 0.25 tokens per byte) undercounts this text by
1.7x to 2x (D4): its 11,111-token estimate for the five P renderings is 17,000 to 19,000
measured. {#estimate-undercount}

## Defects found in the product renderer {#defects}

None is in `workflow/bug_registry.md` (searched by mechanism); the lead allocates ids. All
four bear on 24.6 whatever form it picks, because P stays `rmx context`'s output. {#defects-lead}

- **D1. `CALLS` / `CALLED BY` read backwards for a concept anchor.** For a concept anchor the
  `calls` bitmap holds the entities that call the anchor (checked on the catalog copy:
  `build_context`'s `calls` rows are its tests and `cli.py::memory_recall`; its `called_by`
  rows are `_render_header`, `_apply_budget`, `estimate_tokens`, which it calls), but
  `LINKAGE_LABELS` (`src/refmatrix/context.py:40`) prints them as `CALLS` and `CALLED BY`,
  while every other label (`DEFINED BY`, `MENTIONED IN`, `IMPORTED BY`) reads from the anchor.
  For a code-entity anchor (`_entity_anchored_rows`) the same labels are right. `rmx context
  <function>` resolves to the concept first, so the default path shows the wrong reading.
  Measured cost: 4 of 4 direction questions wrong in P, both models. `.refmatrix/PRIMER.md`
  prints the same bitmaps under the same names (`build_context(224) called_by:15 calls:83`:
  83 callers, 15 callees), so it reads backwards too. {#d1}
- **D2. A non-code content hit prints no file.** `_single_location`
  (`src/refmatrix/context.py:1502`) returns nothing for a `content` entry that is not code, so
  10 of s3's 15 rows carry no file in P; the bundle has it (`path`). {#d2}
- **D3. A section anchor shows none of its inbound edges.** A concept anchor reads only its
  `concept_id` side (`_concept_rows`); typed `rel:` edges INTO a section are stored on the
  `entity_id` side. `rmx context plan-of-plans#queue` returns 1 neighbour (`part-of`) while the
  copy holds 112 inbound `implements`, 54 `depends-on` and 827 `mentions` rows for it (and a
  second entity of the same name); `claude#no-silent-failures` likewise returns 1. The brief's
  "doc section's links" subgraph had to use ADR 0007's `#amendments`, whose edges are outbound. {#d3}
- **D4. `estimate_tokens` undercounts by 1.7x to 2x** on this text ([[#estimate-undercount]]).
  A 9,500-byte hook clamp is unaffected (it counts bytes), but a `max_tokens` budget admits
  about twice the tokens it names. {#d4}

## Method {#method}

**Bundles.** One `rmx context` bundle per subgraph, through the path users run:
`scripts/rmx-master context <ref> --format json --no-grep` (the deployed `rmx`, the daemon's
`build_context`, degree 1; `--no-grep` so the read could not learn into the live store), with
`--max-entities 28` for s1 and s5 to stay inside 12 to 30. Refs: `build_context`,
`feedback_store_calls_via_daemon`, `bug-098`,
`refmatrix/adr-0007-instruction-architecture#amendments`, `require_daemon`. Picked by typed
degree on a read-only copy of `catalog.read.duckdb` under a short `mkdtemp()` root. {#bundles}

**Forms.** All three render the SAME bundle JSON (`relform.py`). P is the product's own
`render_text` run on the bundle rebuilt from the JSON; it equals the CLI's text output byte for
byte for all five (`check_p`). S: a legend of purpose-named cell codes with their direction
from the anchor (`cr = calls the anchor (a caller) [linkage calls]`), one row per distinct entity
(`#rank name [kind] @path | code:value ... | n=<non-empty cells>`), values `L<n>` (the edge's
line in the row's file), `A:<n>` (in the anchor's file), `w<x>` (weight); the `rel:` edges a
memory row's own body declares become `>verb:target` cells; rows in bundle rank order, then
the body-edge targets that are not rows, listed by id. G: the same legend, every column on
every row, `.` for empty. S and G carry the relational facts only and drop the prose payload
(snippets, tldrs, bodies) that P keeps; no question asks for prose content. {#forms}

**Questions.** 8 per subgraph (`questions.py`), every answer computed from the bundle, never
typed: membership, counts, two-hop through a shared file or a memory's own `rel:` edges, typed
verbs, edge lines, a row in a different column, a row in two columns, and one direction
question for each code subgraph. A first draft's s1 q4 ("which file holds the most callers")
was a tie (8 and 8) and was replaced before any reader ran. {#questions}

**Readers.** 30 subagents, one per (subgraph, form, model): type `claude`, `model` opus or
sonnet, effort low. Each made two Bash calls: `cat` of its prompt file (an opaque name
`k01`..`k15` under the session temp root, so the form was not in the path), then a heredoc
writing its JSON answer. The prompt held the rendering and the questions only. Three trial
readers, all on k04 with Sonnet, returned nothing (subagents here deliver text only through a
handback tool, which they did not use); the fourth wrote its file and is the scored
`k04-sonnet`: 33 spawns, 30 scored. The brief's usage cut (`94deb3e0`: 3 Sonnet readers on 3
subgraphs) reached the agent after all 33 had run, because its limits line was invalid until
`99fd314d` (bug-548); the lead kept the 30-reader result rather than spend more on a smaller
re-run. {#readers}

**Scoring** (`score.py`): exact answers only; a file question compares file names. One rule
was added after the first pass: a one-element list holding the right name counts as that name.
It moved 7 answers to right (P 1, S 3, G 3), all on s4's two single-name questions, where
readers took "a list question takes a JSON list" to cover them. Before the rule: P 72, S 76,
G 76 of 80; the order is unchanged. {#scoring}

## Limits {#limits}

- 80 answers per form, one reader per cell, one run each: a 1-answer gap is noise; the 6-answer
  gap is the two defects. Readers ran at effort low with an 82,000-token system context around
  a 1,000 to 7,600-token rendering, as an injected block would sit.
- The questions are relational only. S and G cannot answer what a memory or section SAYS; P
  can. 24.6 needs the prose somewhere (see the recommendation).
- G had at most 10 cell columns. A wide grid or bit strings (L478's worry) was not tested.
- Tokens are measured on whole reader runs, not tokenized directly (no external tokenizer
  call was allowed); the direct P - S difference is the firm number.

{#limits-list}

## Recommendation for 24.6 {#recommendation}

1. Render the relational block as S: legend of purpose-named codes stating each relation's
   direction from the anchor, one row per entity with only its non-empty cells, row totals,
   stable ids, ranked rows first, nothing dropped. Same accuracy as prose on shared facts, 39%
   of the bytes, about 2,700 fewer tokens per 15-28-entity subgraph.
2. Keep prose content out of that block: a row's id expands it (`rmx context <name>`), or a
   separate block labelled by kind carries the top bodies under the byte cap
   ([[feedback_injection_presentation_rules#rule]]).
3. Do not use G: no accuracy gain here, 9% more bytes, and its width grows with every linkage.
4. Fix D1 and D2 in `render_text` regardless: P stays the CLI's output, and a reader of P
   gets every caller/callee question backwards today. D3 decides whether a section's links can
   be injected at all; D4 decides whether 24.6's token budgets mean what they say.

{#recommendation-list}

## Files {#files}

`relational-context-form-2026-12/`: `relform.py` (the three renderers and the P check),
`questions.py` (questions and computed answers; writes `questions.json` and the prompts),
`score.py` (scores, token fits; writes `scores.txt`), `reader_key.json` (opaque name to
subgraph and form), `usage.json` (each reader's tokens), `answers/` (the 30 answer files),
`data.tar.gz` (the five bundles as JSON and CLI text, the 15 renderings, the 15 prompts; kept
packed so the watched tree does not ingest memory bodies and paths as corpus). It holds memory
bodies and absolute paths, so it is not committed to the public repo (lead, 2026-12-04): it is on
branch `perf-relform-data` of the clone `/Volumes/littlebig/refmatrix-perf-relform` only. Re-run:
`git -C <clone> show perf-relform-data:<this dir>/data.tar.gz > data.tar.gz`, `tar xzf
data.tar.gz`, then `PYTHONPATH=src .venv-eval/bin/python` each script. {#files-list}
