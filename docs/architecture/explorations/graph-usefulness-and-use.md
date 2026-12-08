---
gmd: "0.1"
id: exploration-graph-usefulness-and-use
title: "Exploration: make the graph useful and used (starter notes, 2026-12-08)"
tags: [exploration, graph, recall, mentions, supernodes, traversal, intuition]
metadata:
  node_type: exploration
  status: drafting
  created: 2026-12-08
---

# Exploration: make the graph useful and used {#root}

**Date:** 2026-12-08 (starter notes; the exploration runs after 0.96.0, L594, POP row gx).

rel: implements -> [[plan-of-plans#queue]]
rel: derives-from -> [[ledger-rulings#rulings]] {row="L594"}
rel: depends-on -> [[project_intuition_context_butler]]

## Why {#why}

The user, 2026-12-08 (L594): crap terms pollute the graph and obscure its expressiveness; the
`mentions` relation needs a serious rethink (doc-level term counts one option); the usefulness of
the many traversal options has never been explored; and the agents (the lead included) do not
use the query interface, tldr's blast radius, `rmx grep` or the code tooling, while they do use
the memory subsystems, handoff/save-state/recall-state and STM. The goal is the one the project
started under as "intuition": the right structured context at the right time, unasked (a
context butler), with recall as good as the captured metadata allows. {#why-body}

## What the graph holds today {#today}

Measured 2026-12-08 on a read-only copy of the dev store's `catalog.read.duckdb` (2.53 M links,
204,773 concepts, 90,623 linked entities). {#today-lead}

- **Who the links come from.** 89% of links start at a `concept` entity; GMD section nodes
  (`<doc>#<anchor>`) are where body postings hang: 1,667,318 `mentions` (66% of all links) and
  460,321 `lead` (18%) from 28,716 section nodes in 2,095 docs. Docs, memories and code are the
  rest (code 230 K, doc 35 K, memory 17 K). {#today-sources}
- **The supernodes are words.** By entities reached: `only` 7,682, `one` 7,317, `every` 6,116,
  `store`, `file`, `run`, `test`, `row`, `read`, `fix`, `bug`, `task` (4,700-5,500 each). None is
  marked `noise`; the top 100 concepts hold 17.5% of links, the top 1,000 49.8%. {#today-hubs}
- **Filler words.** 185 English function words hold 192,034 links (7.6%); 100 of them are not in
  the shared `terms.STOPWORDS` (86 words, of which only `one` is in the top 40), and those hold
  6.1%. {#today-filler}
- **The caps that exist never fire.** `assoc` and `prune-noise` cut at df > 25% of entities,
  `consolidate` at 10%; PPR and PageRank filter some hub kinds. The largest hub reaches 8.5%,
  and only 14 concepts pass 5%. Each consumer has its own cap. {#today-caps}
- **Section vs doc postings.** Rolled up per doc, the `mentions` postings fall from 1.67 M to
  0.92 M (45% fewer, ~30% of all links): a word rarely recurs across one doc's sections. The
  median doc has 8 sections (p90 29, p99 97); the largest are `finished-bugs` (441 sections),
  `bug_registry` (382), `bsd-impression-anchors` (340). {#today-granularity}

## The 30% cut (2026-12-08) {#top-30}

The 231 heaviest concepts hold 30.1% of all links (1,732 to 11,427 links each); all are bare
words but `kind/function` (a type facet), and only 6 are in `terms.STOPWORDS`. Cutting 30% of
concepts by count instead (52,362 terms) would remove 94.7% of links, the whole term index.
The top 500 with link counts and shares are in
`workflow/measurements/graph-top500-terms-2026-12-08.tsv` (they hold 38.7%: top 100 17.5%,
top 300 31.0%). Grouped by the lead, by hand: {#top-30-lead}

- **Filler (~40):** only, one, every, each, never, first, second, two, three, four, same, own,
  under, both, does, nothing, still, through, now, against, none, over, why, other, already,
  without, must, cannot, once, whose, plus, also, because, there, next, inside, how, until,
  here, whole, pre. {#top-30-filler}
- **Generic words (~95):** file, files, run, runs, read, reads, write, writes, written, test,
  row, rows, fix, line, lines, body, path, log, check, code, live, new, rule, status, table,
  name, names, named, root, list, real, call, calls, pass, passes, passed, state, open, opened,
  text, change, changes, changed, set, says, holds, output, fails, failed, fail, failure,
  command, head, time, full, count, counts, needs, order, copy, case, exit, add, true, start,
  error, built, source, carries, entry, apply, tool, kind, item, exists, dir, clean, record,
  shape, key, edit, result, returns, found, note, default, local, step, keeps, stays, measured,
  unchanged. {#top-30-generic}
- **Project words (~60):** refmatrix, rmx, daemon, memory, store, src, cli, session, branch,
  commit, commits, hook, hooks, claude, recall, master, main, gmd, context, merge, tree, agent,
  project, ingest, hub, git, docs, doc, clone, grep, json, verb, verbs, prompt, scope, index,
  partition, writer, deploy, scripts, scan, mcp, sync, lane, handoff, repo, query, catalog,
  graph, lock, queue, save, suite, fixture, mutation, probe, dev, base, budget, lint, stale.
  {#top-30-project}
- **Process words (~35):** plan, plans, task, bug, lead, spec, bsd, red, green, review, gate,
  release, report, guard, round, fixed, process, imp, evidence, closed, summary, registry,
  decision, bullshit, finding, findings, build, rules, fold, pattern, class, merged, symptom,
  audit, workflow. {#top-30-process}

## Parts of speech and stoplists (2026-12-08) {#pos}

The top 500 tagged with nltk 3.10.4: each term's primary part of speech is WordNet's commonest
sense, and the Penn tagger's tag for a word WordNet lacks. Per term:
`workflow/measurements/graph-top500-pos-2026-12-08.tsv`. {#pos-lead}

| part of speech | terms | share of all links |
|---|---|---|
| noun | 202 | 14.9% |
| verb | 148 | 11.6% |
| adjective | 59 | 4.2% |
| not in WordNet (rmx, gmd, src, json, grep, duckdb, ...) | 36 | 2.7% |
| adverb | 20 | 1.9% |
| preposition or conjunction | 16 | 1.3% |
| determiner | 8 | 0.9% |
| number | 6 | 0.9% |
| pronoun | 3 | 0.2% |
| modal | 2 | 0.1% |

{#pos-table}

- **The noun/verb split is soft.** 234 of the 500 can be either (18.6% of all links); WordNet's
  commonest sense makes file, plan, test, lead, hook and commit verbs, and here they are mostly
  nouns. {#pos-ambiguous}
- **Stoplists catch little.** nltk's English list (198 words) and `terms.STOPWORDS` (86) together
  hold 38 of the 500 (100,340 links, 4.0%): only, one, each, under, same, own, both, does,
  through, against, why, over, now, other, must, whose, once, because, there, how, until, here,
  about, did, below, above, these, those, itself, done, yes, too, more, may, again, most, and
  `keyword/one`, `keyword/its`. 30 function words are in neither list: every, never, two,
  still, none, three, already, without, plus, also, inside, four, back, exactly, since,
  outside, later, instead, across, either, alone, another, five, neither, whether. In the four
  large classes (445 terms) the lists catch 8: why, yes, does, did, same, own, other, done.
  {#pos-stoplists}
- **Generic words are most of the low-meaning mass.** The hand lists ([[#top-30-filler]],
  [[#top-30-generic]], ranks 1-231 only) put 107 of those 445 in filler or generic, 12.2% of all
  links: ordinary content words (file, run, read, row, line, check, change, says, holds, new,
  real, full), which no stoplist holds. Past rank 231, words with 15 or more WordNet senses are
  the next candidates: see, answers, found, match, seen, hold, clean, last, dropped, keep, kept,
  left, work, bound, stop, drop, ran, moved, level, block, split, home, makes, hand, checks,
  takes, checked, carry, leaves, answer, goes, pop, top, reading, drops, cut, move, end,
  matches, running, done, walk, get, model, gets, range, post, loop, covers, killed, shows,
  section, point, stay, part, moves, raises, cross, form, short, close, lands, hit. Sense count
  alone also takes words this project uses precisely (section, block, level, model, loop, pop,
  killed; above rank 231, lead, review, hook, release, lock, master, finding), so a cut needs a
  protected project vocabulary. {#pos-generic}
- **What it means:** a stoplist alone barely touches the graph. Choosing the words to drop takes
  the corpus (how evenly a word spreads over docs and sections) plus that protected vocabulary.
  {#pos-means}

## What we already know {#known}

- **The section is the answer unit.** `rmx context` returns a section with its `path:line`;
  0.36.0 made section nodes rankable and took `context` hit@20 from 0.022 to 0.433
  (`project_context_nl_ref_fixes`). At doc level the big structured docs would contain nearly
  every word: the supernode problem one level up. {#known-unit}
- **`lead` measured a win** on held-out questions, and it needs sections
  (`project_structural_signal_lead_wins`). {#known-lead}
- **36.5's replay:** strength order reaches 11/46 at 2 KB and 13/46 at 4 KB; BM25 and strength
  reach disjoint rows; a split block reads 19/46 at 4 KB post hoc (POP row 36). {#known-replay}
- **Pull is not the target.** An agent pulling from raw logs with SQL and full-text search beats
  memory systems on question-answering benchmarks (Hatchery, 2026-12-02), but those benchmarks
  ask first; rmx's job is the item that arrives unasked, and no pull arm is run (L595,
  `project_intuition_context_butler`). {#known-pull}

## Options touched on {#options}

1. **Stoplist at write, purge once.** Extend the shared stoplist at ingest (body terms, lead
   keys, phrase keys) so filler words are never written; purge existing postings per store
   (a live-store write: announced, backed up). {#opt-stoplist}
2. **One read-time hub cap** for graph walks (neighbors, PPR, composite, scan-prompt), one
   function with a threshold that fires on this corpus, instead of each consumer's own; project
   words (`store`, `daemon`, `memory`) stay in BM25, damped only in walks. {#opt-hub-cap}
3. **Doc-level postings with a query-time section pick:** store per doc, then re-score only the
   top docs' sections from the files; keeps the answer unit, drops ~750 K links, changes BM25's
   df (counted per doc), so it ships only if the replay and MemAware hold. {#opt-doc-level}
4. **Leave `lead` and the section unit as they are** unless a measurement says otherwise.
   {#opt-keep}
5. **A structural graph (L597, the user):** nodes and edges from GMD anchors, `rel:` edges and
   resolved wikilinks, plus the code call graph; word matching stays with full text (BM25) and
   similarity with dense vectors, each its own method. {#opt-structural}

   Today's store (2026-12-08 copy, 2.54 M links): term postings (`mentions` and `lead` from body
   words) are 89.1% (2.26 M); the code graph (`calls`, `called_by`, `defines`, `imports`, `is_a`,
   `has-part`) 5.5% (141 K); aliases (`same_as`, `denotes`) 3.6% (91 K); GMD `part-of` 1.2%
   (30 K); `rel:` edges 0.6% (14.3 K, 18 verbs). **Prose wikilinks are not node-to-node edges
   today:** the bridge stores each as a `mentions` of a concept named by the bare anchor (or the
   doc id), so `[[bsd-331-8c40228d#b-1]]` and every other report's `#b-1` are one concept `b_1`
   (264 links). At least 2,341 such concepts and 11,033 links; a lower bound, since an anchor
   name first met as a body word keeps the word's concept (`root`, `why`, `lead`). A structural
   graph needs that first: a wikilink as an edge to the node it resolves to: bug-667, at the end of 0.94.x (L598).
   {#opt-structural-today}

rel: derives-from -> [[ledger-rulings#rulings]] {row="L597"}

## Questions for the exploration {#questions}

- Which traversals answer what grep cannot, on real lookups from this repo's work: `rmx query`
  (the DSL and PQL), `neighbors`, `co-occur`, `context --expand/--hit-lines`, tldr's call graph
  and impact, `rmx grep`? {#q-traversals}
- Who calls what today: `cli.log` and `query.log` per agent and per session; how often an agent
  reaches for grep, `sed` or a raw read where an rmx surface would answer. {#q-usage}
- What would make the useful ones used without being asked: push at the action (hooks, the
  brief's pack), better first results, or fewer surfaces. {#q-push}
- What the cleaned graph changes in the replay, MemAware and the CodeSearchNet eval, measured
  through the production path. {#q-measure}
- What reads the term postings today (`content_rank`'s BM25, scan-prompt, `co-occur`, `assoc`,
  PPR and PageRank, the primer, `prune-noise`), what each would read in a structural graph, and
  whether BM25 then needs its own full-text index. {#q-postings-readers}
- The structural graph ([[#opt-structural]]) measured: walks over `rel:` edges, resolved
  wikilinks, `part-of` and the call graph, with BM25 and dense as separate arms, on the replay,
  MemAware and CodeSearchNet, through the production path. {#q-structural}
