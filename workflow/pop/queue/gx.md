---
gmd: "0.2"
id: pop/queue/gx
title: "POP row gx: Make the graph useful and used"
tags: [pop-row]
metadata:
  node_type: pop-row
---

# Make the graph useful and used {#gx}

order: 200
item: **Make the graph useful and used** (L594, Q347; [[project_intuition_context_butler]])
state: **ruled** (L594): an exploration, not a stoplist ticket. (1) **Cull and filter:** filler words hold 7.6% of all links (185 words; 100 missing from `terms.STOPWORDS`, 6.1%); the hubs are BM25 body postings on section nodes (66% of links, `lead` 18%); today's 25% df caps never fire (top hub 8.5% of 90,623 entities). (2) **Rethink `mentions`:** doc-level term counts (cuts section postings 1.67M to 0.92M) vs per-section, with the answer unit and `lead` kept; measured, not assumed. (3) **Usefulness of the traversals we have:** `rmx query` DSL, `neighbors`, `co-occur`, `context --expand`, tldr's call graph and impact, `rmx grep`: what each answers that grep cannot, on real lookups. (4) **Why they go unused:** agents (the lead included) use memory, handoff/save/recall-state and STM, not the code tools; read `cli.log`/`query.log` for who calls what, and find how the right result arrives unasked (push, the butler). (5) **A structural graph** (L597): GMD anchors, `rel:` edges, resolved wikilinks and the call graph only, BM25 and dense as their own methods (today 89% of links are term postings; prose wikilinks are stored as bare anchor-name concepts, not edges). Starter notes: [[exploration-graph-usefulness-and-use]]; **next:** the exploration, scheduled after 0.96.0 (the user, 2026-12-08), its findings to the user before any spec
release: after 0.96.0
refs: L594, Q347, L557, L597
