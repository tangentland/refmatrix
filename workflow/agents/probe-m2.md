---
gmd: "0.1"
id: agent-brief-probe-m2
title: "Brief: probe-m2, POP row M2: does a project doc's rel: to a memory id bind across partitions? One read-only probe on a throwaway store"
tags: [agent-brief, m-lane, m2, probe, gmd, partitions, memory, plan-26]
metadata:
  node_type: brief
  created: 2026-11-29
---

# probe-m2: the cross-partition `rel:` probe {#root}

rel: implements -> [[task-26.5-memory-organise-verb#fresh-rel]]
rel: depends-on -> [[plan-review-fable-2026-11-14-memory#memory-d3]]

POP row M2 (L106, L128). 26.5's R-220f is marked "proposed": its RED waits for this probe's report
([[task-26.5-memory-organise-verb#fresh-rel]]). The question: when a project-partition GMD doc
carries `rel: related-to -> [[<memory id>]]` and the memory row lives in another partition, does
the edge bind to that memory row, stay pending, or bind to something else (a `kind=doc` twin or a
same-named concept)? Answer it for master's code, on throwaway stores only. This is the M lane:
nothing is built, and nothing under `src/` changes. {#lead}

## Where {#where}

- A read-only clone, `/Volumes/littlebig/refmatrix-probe-m2`, at master `e486865a`. Write only
  scratch files and your report. Never commit.
- Run the probe from the clone's code (`PYTHONPATH=<clone>/src`, the dev interpreter
  `/Users/tholley/claude_tools/refmatrix/.venv-eval/bin/python`), against throwaway stores
  under a SHORT `mkdtemp()` root, with a throwaway `HOME`. A daemon socket path must fit in
  about 104 bytes. If you start a daemon, start it on that throwaway root only, and stop it
  before you finish. Unset `REFMATRIX_ROOT` for every run.

{#where-body}

## The cases {#cases}

For each case, report three things:
- the bound target's entity id, kind and partition, or the `pending_refs` row;
- the route that ingested it (`rmx ingest-gmd`, `sync`, or the memory bridge `ingest-gmd
  --as-memory`);
- the code path that decided it (`ingest_gmd.py::_resolve_target_eid` and its callers;
  `store.py`'s pending rows).

1. **Same partition.** A project doc cites a memory id, and the memory file is ingested as
   `kind=memory` into the project partition. This is refmatrix's own layout (Q9).
2. **Cross partition.** The same, but the memory is in a separate memory partition of the same
   store.
3. **A twin exists.** A `kind=doc` twin of the memory id is also in the project partition, as a
   doc walk mints it (bug-220). Which row does the edge bind to? What happens to the edge when
   the twin is purged (`purge_entity`)? Does anything re-pend it?
4. **Order.** For cases 2 and 3: the doc ingested before the memory, and after it.
5. **Cross store.** If the code reaches it, the memory is in another store (the global
   `~/.refmatrix` model, built as a second throwaway store).

{#cases-body}

## Rules and report {#rules}

- You are read-only against every live refmatrix store. For lookups, use
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master <verb> …` (read verbs). Never open
  `Store()` on a live `.refmatrix/`. Never run `find /`, and never export `REFMATRIX_ROOT`. Run
  no test lane; this is a probe script in your scratch dir.
- Orient first: `rmx-master memory recall "cross-partition rel memory id bind pending"`, and
  read the bug-216, bug-220 and bug-264 rows in `workflow/bug_registry.md`.
- **Box: 60 minutes.** Return the report as text:
  - one table, case × route → bound target or pending;
  - the decisive code lines;
  - what R-220f's "stays pending" reading should become;
  - your probe script, inline, so the lead can re-run it.

{#rules-body}
