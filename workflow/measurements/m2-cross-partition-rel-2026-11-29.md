---
gmd: "0.1"
id: measurement-m2-cross-partition-rel-2026-11-29
title: "M2: a project doc's rel: to a memory id binds the memory only in the citer's own partition; cross partition and cross store it stays pending for good, a same-partition twin wins, and the twin purge loses the edge"
tags: [measurement, m2, gmd, partitions, memory, plan-26]
metadata:
  node_type: measurement
  created: 2026-11-29
  sha: ac4015da
  agent: probe-m2
---

# M2: cross-partition `rel:` to a memory id {#root}

rel: evidence-for -> [[task-26.5-memory-organise-verb#fresh-rel]]
rel: evidence-for -> [[plan-review-fable-2026-11-14-memory#memory-d3]]
rel: derives-from -> [[agent-brief-probe-m2]]

Probe-m2 measured, on master's code at `ac4015da` (`e486865a` plus the dispatch commit), where
a project doc's `rel: related-to -> <memory id>` edge lands. The memory row binds only when it
is in the citer's own partition. In another partition, or in another store, the edge never
binds: it stays pending with no end, unless a concept with the same name exists in the citer's
partition, in which case it binds to that concept. A `kind=doc` twin (bug-220) in the citer's
partition always wins over the memory row. Purging the twin removes the edge, and nothing puts
it back to pending. {#answer}

## How it was run {#method}

- Throwaway stores only: short `mkdtemp()` roots under `/private/tmp/m2…`, a throwaway `HOME`,
  `REFMATRIX_ROOT` unset, `PYTHONPATH` = the clone's `src`, interpreter `.venv-eval`. No daemon
  and no hub were started. The roots were removed afterwards and no stray process is left.
- Library run: every case calls each route the way the daemon's ingest body does
  (`with st.with_partition(P): ingest_gmd_paths(...)`; `sync.sync_files` for sync; the bridge is
  the same body with `as_memory=True` and `marker_roots=[memdir]`).
- Entry-point run: C2a and C3a also ran through the real `rmx` click entry point, in process
  with no daemon, with the memdir at a real-shaped `$HOME/.claude/projects/<slug>/memory`.
  Its results agreed with the library run in both cases.
- The memory partition is the project partition `proj`, or the legacy split `memory-proj`
  where the case says so. That is what `verbs.memory_partition` picks when that partition row
  exists.

{#method-body}

## Results: case × route {#results}

Routes: the doc route is `rmx ingest-gmd <file>` or `rmx sync -f <file>`; the bridge is
`rmx ingest-gmd --as-memory <memdir>`. "Pending" means two `pending_refs` rows in partition
`proj`, sources `cite-doc` (doc) and `cite-doc#root` (concept).

| case | order / steps | ingest-gmd | sync | entry point (CLI) |
|---|---|---|---|---|
| C1 same partition | doc first, then bridge into `proj` | pending, then bound to **memory @proj** when the bridge runs | same | – |
| C1 | bridge first, then doc | bound to **memory @proj** at once | same | – |
| C2 cross partition (`memory-proj`) | doc first, then bridge | **pending**; still pending after re-ingesting the unchanged doc; re-pended after an edit; never bound | same | same (CLI C2a) |
| C2 | bridge first, then doc | **pending**, never bound | same | – |
| C2c | cross partition, and a prose mention of the memory id elsewhere in `proj` | bound to **concept `<memory id>` @proj, path-less** (not the memory, not pending) | same | – |
| C2e | pending first, then the same-named concept appears | stays pending while the doc is unchanged; **bound to the concept** after an edit | same | – |
| C2d | cross partition, then `merge_partition(memory-proj → proj)` (Q9) | still pending after the merge; bound to **memory @proj** only on the next bridge run, even though the memory file was unchanged and skipped | same | – |
| C3a twin, same partition | twin, then doc | bound to the **twin (`doc` @proj)**. The bridge then purges the twin: **edge gone, no pending row**. Unchanged doc re-run (both routes): nothing. After an edit: bound to **memory** | same | same (CLI C3a) |
| C3b twin, same partition | doc first (pending), then twin | the twin walk turns the pending rows into edges to the **twin**; the bridge purges it: **lost, no pending row** | same | – |
| C3c twin @proj, memory @memory-proj | twin, doc, bridge | edge stays on the **twin**: the bridge's purge is partition-scoped, so the twin and the memory row coexist. An explicit `purge_entity(twin)` loses the edge with no pending row; after an edit it is **pending**, never bound to the memory | same | – |
| C3d | bridge, then twin, then doc | bound to the **twin** | same | – |
| C5 cross store (memory in a second store, the global-store model) | either order | **pending** in the project store; the global store gets nothing; the code never looks in another store | – | – |

No case left an edge pointing at a deleted id. {#results-table}

## The code lines that decide it {#code-lines}

All lines at `ac4015da`.

- `src/refmatrix/ingest_gmd.py:490-523` `_resolve_target_eid`: a bare target is looked up as
  `doc`, then `memory`, then `concept`, one `store.get_entity` call per kind. This order is why
  the twin wins (C3) and why a concept takes over (C2c, C2e). {#cl-resolve}
- `src/refmatrix/store.py:3170` `get_entity`: `WHERE partition_id=? AND kind=? AND name=?`,
  using the active partition. This is the cross-partition miss. {#cl-get-entity}
- `src/refmatrix/daemon.py:3887`: the whole batch runs inside
  `with d._st().with_partition(partition)`. `src/refmatrix/verbs.py:418` `memory_partition`
  picks `memory-<project>` when that partition exists, otherwise the project partition. {#cl-partition}
- `src/refmatrix/ingest_gmd.py:2145-2156`: an unresolved target becomes `add_pending_ref` in
  the active partition (`store.py:6020`). {#cl-pend}
- `src/refmatrix/store.py:6083` `pending_refs_for`: reads only the active partition's rows, so
  `resolve_pending_refs` (`ingest_gmd.py:2253`) never sees a project-partition row during a
  bridge into `memory-proj`. {#cl-resolve-pending}
- `src/refmatrix/ingest_gmd.py:1722-1727`: the bridge's twin purge matches
  `partition_id = <active> AND kind='doc' AND name AND path IN (…)`. That is why it fires in
  C3a/C3b and does not fire in C3c. {#cl-twin-purge}
- `src/refmatrix/store.py:6738-6743` `purge_entity`: deletes `entity_links` on both sides and
  `pending_refs WHERE source_id=?` only. Inbound edges are not re-pended. {#cl-purge}
- The gates that skip an unchanged citer: the content-hash gate at `ingest_gmd.py:1677-1680`
  and the mtime gate at `sync.py:264`. `rmx sync -f` on a citer first ingested through
  `ingest-gmd` does reach the GMD pass, but the hash gate still skips it (CLI C3a). {#cl-gates}
- `src/refmatrix/store.py:1571-1610` `_merge_pending_refs`: moves rows to the new partition and
  resolves none. `ingest_gmd.py:1926-1935` puts skipped-unchanged docs into `batch_names`, so
  the next bridge after a merge does bind (C2d). {#cl-merge}
- Line drift: the 26.5 spec cites `store.py:6860` for "clears pending rows by source only". At
  `ac4015da` that line is `store.py:6743`. {#cl-drift}

## What R-220f's reading should become {#r-220f}

1. **Same partition (refmatrix's own layout): the premise holds exactly.** The bridge purges the
   twin and the edge is lost; it comes back only after the citer is edited or force-reingested.
   Re-pending before the purge, in the citer's partition, is enough: the bridge's own
   `resolve_pending_refs` at the end of the batch already has the memory id in `batch_names`,
   so it would bind the edge to the memory row in the same run. That makes
   `rerouted_rel_rebound` reachable with no second pass. {#rec-same}
2. **Cross partition: "stays pending" is right, but drop "or not yet".** At master nothing ever
   binds a project-partition pending row to a row in `memory-<project>`. Pending is the end
   state, not a wait. It ends only through a merge (Q9) followed by another bridge run; the
   merge on its own resolves nothing (C2d). {#rec-cross}
3. **Name the partition the re-pend row is written in, because it decides the outcome.**
   Written in the citer's partition, it stays pending (point 2). Written under the bridge's
   `with_partition(memory-<project>)`, the bridge's own resolve step would find it and bind the
   edge across partitions: `entity_links` has no partition column, so nothing blocks that. That
   would be a de facto yes to memory D3, so it has to be a decision, not a side effect of how
   the fix is built. {#rec-partition}
4. **Add a third outcome: bound to a same-named concept.** When the memory row is not in the
   citer's partition and a concept with the memory id's name exists there, the edge binds to
   that path-less concept (C2c). A pending row turns into that concept bind on the citer's next
   re-process (C2e). The (g) leg's seeded store should either guarantee no same-named concept
   exists, or assert this outcome explicitly. {#rec-concept}
5. **Cross-partition twin: at master the bridge does not purge it.** The edge stays on the
   twin, which coexists with the memory row (C3c). R-220f's "after the walk and the rerouted
   group's bridge, each edge is one of two things" therefore depends on 26.5's own reroute
   purging the twin in the citer's partition. When that purge happens, the edge must become a
   pending row in the citer's partition (point 2), not an edge. {#rec-twin-cross}
6. **Cross store, legs (g)/(c): confirmed.** One pending row in the citing store and no edge to
   a dead id. The resolver takes one store and never reaches another. {#rec-store}

## Incidental finding {#incidental}

For one unresolved `rel:` line the ingest report says `unresolved refs: 2` and lists it twice,
the second time with doubled brackets around the target. The line is appended once per
wikilink (`ingest_gmd.py:2147`) and again as the whole target string (`ingest_gmd.py:2189`).
It is a report-text defect only; no edges are affected. Not registered: it needs a bug id from
the lead. {#incidental-report}

## Caveats {#caveats}

- In the CLI runs the memory embed failed with `ModelNotCached`, because the throwaway HOME has
  no model cache. That has nothing to do with edges.
- In the CLI runs the doc walk over the real-shaped `.claude/projects/<slug>/memory` dir did
  collect the memory file, so the bug-220 twin does get minted under a hidden path.

{#caveats-body}

## Probe script: library routes, every case {#script-main}

Run:
`env -u REFMATRIX_ROOT HF_HUB_OFFLINE=1 /Users/tholley/claude_tools/refmatrix/.venv-eval/bin/python -I probe_m2.py`.
It takes about 4 s; set `M2_KEEP=1` to keep the root.

```python
"""probe-m2 (POP row M2): does a project doc's `rel: related-to -> [[<memory id>]]` bind to the
memory row, stay pending, or bind to something else? Throwaway stores only.

Run (from any cwd; REFMATRIX_ROOT must be unset; HOME is replaced before refmatrix imports):
  env -u REFMATRIX_ROOT PYTHONPATH=/Volumes/littlebig/refmatrix-probe-m2/src HF_HUB_OFFLINE=1 \
    /Users/tholley/claude_tools/refmatrix/.venv-eval/bin/python -I probe_m2.py

Each route is called the way its production entry point calls it:
  doc route  `rmx ingest-gmd <files>` = daemon `_run_ingest_gmd_body`:
             `with st.with_partition(P): ingest_gmd_paths(st, collect_gmd_files(targets))`
  sync route `rmx sync <file>` = `sync.sync_files(st, [file], project_root)` (bound partition)
  bridge     `rmx ingest-gmd --as-memory <memdir>` = the same body with as_memory=True,
             partition = verbs.memory_partition(root) (`memory-<proj>` when that row exists,
             else the project partition), marker_roots=[memdir]
No daemon, no hub, no CLI process: one in-process Store per throwaway root, as the daemon holds.
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

assert "REFMATRIX_ROOT" not in os.environ, "unset REFMATRIX_ROOT"
BASE = Path(tempfile.mkdtemp(prefix="m2", dir="/tmp")).resolve()  # /private/tmp/m2XXXX
os.environ["HOME"] = str(BASE / "h")
(BASE / "h").mkdir()
os.environ.setdefault("HF_HUB_OFFLINE", "1")
CLONE = Path("/Volumes/littlebig/refmatrix-probe-m2")
sys.path.insert(0, str(CLONE / "src"))

import refmatrix  # noqa: E402
assert str(CLONE) in refmatrix.__file__, refmatrix.__file__
from refmatrix.ingest_gmd import collect_gmd_files, ingest_gmd_paths  # noqa: E402
from refmatrix.store import Store  # noqa: E402
from refmatrix import sync as sync_mod  # noqa: E402

MID = "feedback_probe_target"          # the memory id the project doc cites
PROJ_P = "proj"                       # project partition
MEM_P = "memory-proj"                 # the legacy split memory partition (cross-partition leg)

MEM_MD = (f'---\ngmd: "0.1"\nid: {MID}\ntitle: "Probe target memory"\ntags: [feedback, probe]\n'
          f'metadata:\n  node_type: memory\n  type: feedback\n---\n\n'
          f'# Probe target memory {{#root}}\n\nThe rule body.\n')
CITE_MD = ('---\ngmd: "0.1"\nid: cite-doc\ntitle: "Citing document"\ntags: [t]\n---\n\n'
           '# Citing document {#root}\n\nIntro.\n\n'
           f'rel: related-to -> [[{MID}]]\n')
CITE_MD_EDITED = CITE_MD.replace("Intro.", "Intro, edited.")
# The production producer of a same-named path-less concept: a plain wikilink mention
# resolves only when the target exists, so use a prose token instead (checked below).
MENTION_MD = ('---\ngmd: "0.1"\nid: mention-doc\ntitle: "Mentioning document"\ntags: [t]\n'
              '---\n\n# Mentioning document {#root}\n\n'
              f'See {MID} and `{MID}` for the rule.\n')

_n = [0]


def fresh(label: str):
    _n[0] += 1
    d = BASE / f"c{_n[0]}"
    proj = d / "proj"
    (proj / "docs").mkdir(parents=True)
    root = proj / ".refmatrix"
    root.mkdir()
    memdir = d / "md" / "memory"          # off the project tree, as ~/.claude/projects/*/memory
    memdir.mkdir(parents=True)
    (memdir / f"{MID}.md").write_text(MEM_MD)
    (proj / "docs" / "cite.md").write_text(CITE_MD)
    st = Store(root, partition=PROJ_P)
    st.init()
    return st, proj, memdir


def doc_route(st, proj, partition=PROJ_P):
    files = collect_gmd_files([proj / "docs" / "cite.md"])
    with st.with_partition(partition):
        return ingest_gmd_paths(st, files, project_root=proj)


def sync_route(st, proj, partition=PROJ_P):
    with st.with_partition(partition):
        return sync_mod.sync_files(st, [str(proj / "docs" / "cite.md")], project_root=proj)


def bridge(st, memdir, partition):
    files = collect_gmd_files([memdir], as_memory=True)
    with st.with_partition(partition):
        return ingest_gmd_paths(st, files, as_memory=True, marker_roots=[memdir])


def twin_walk(st, memdir, partition=PROJ_P):
    """bug-220: `rmx ingest-gmd <memdir>` without --as-memory (a doc walk over a memdir)."""
    files = collect_gmd_files([memdir])
    if not files:  # the walk refused the dir: name the file, as `rmx ingest-gmd <file>` would
        files = collect_gmd_files([memdir / f"{MID}.md"])
    with st.with_partition(partition):
        return ingest_gmd_paths(st, files), [str(f) for f in files]


def state(st, note=""):
    con = st._connect()
    pn = dict(con.execute("SELECT id, name FROM partitions").fetchall())
    lid = con.execute("SELECT id FROM linkage_types WHERE name='related-to'").fetchone()
    edges = []
    if lid:
        for r in con.execute(
                "SELECT s.kind, s.name, t.id, t.kind, t.name, t.partition_id, t.path "
                "FROM entity_links el JOIN entities s ON s.id=el.concept_id "
                "JOIN entities t ON t.id=el.entity_id WHERE el.linkage_id=? "
                "ORDER BY s.name", (lid[0],)).fetchall():
            edges.append(f"{r[0]}:{r[1]} -> #{r[2]} {r[3]}:{r[4]} @{pn.get(r[5])}"
                         f" path={'yes' if r[6] else 'none'}")
        # dangling edges (target id not in entities)
        dang = con.execute(
            "SELECT count(*) FROM entity_links el WHERE el.linkage_id=? AND NOT EXISTS "
            "(SELECT 1 FROM entities e WHERE e.id=el.entity_id)", (lid[0],)).fetchone()[0]
        if dang:
            edges.append(f"DANGLING={dang}")
    pend = [f"{pn.get(r[0])}: src={r[1]}({r[2]}) {r[3]} -> {r[4]}"
            for r in con.execute(
                "SELECT pr.partition_id, s.name, s.kind, pr.linkage, pr.target_name "
                "FROM pending_refs pr LEFT JOIN entities s ON s.id=pr.source_id "
                "ORDER BY 1, 2").fetchall()]
    rows = [f"#{r[0]} {r[1]}:{r[2]} @{pn.get(r[3])}" for r in con.execute(
        "SELECT id, kind, name, partition_id FROM entities WHERE name=? ORDER BY id",
        (MID,)).fetchall()]
    print(f"    [{note}]")
    print(f"      rows named {MID}: {rows or 'none'}")
    print(f"      related-to edges: {edges or 'none'}")
    print(f"      pending_refs: {pend or 'none'}")
    return edges, pend, rows


def run_case(title, steps):
    print(f"\n=== {title}")
    st, proj, memdir = fresh(title)
    ctx = {"st": st, "proj": proj, "memdir": memdir}
    try:
        for name, fn in steps:
            out = fn(ctx)
            extra = ""
            if out is not None and hasattr(out, "pending_recorded"):
                extra = (f" (rels={out.rels} pending_recorded={out.pending_recorded}"
                         f" skipped_unchanged={out.skipped_unchanged})")
            elif isinstance(out, dict):
                extra = " " + str({k: v for k, v in out.items()
                                   if k in ("added", "updated", "skipped_unchanged",
                                            "purged")})
            elif isinstance(out, tuple):
                extra = f" files={out[1]}"
            print(f"  step: {name}{extra}")
            state(st, name)
    finally:
        st.close()


S = lambda f: f  # noqa: E731


def doc(ctx, p=PROJ_P): return doc_route(ctx["st"], ctx["proj"], p)
def syn(ctx, p=PROJ_P): return sync_route(ctx["st"], ctx["proj"], p)
def br_proj(ctx): return bridge(ctx["st"], ctx["memdir"], PROJ_P)
def br_mem(ctx): return bridge(ctx["st"], ctx["memdir"], MEM_P)
def twin(ctx): return twin_walk(ctx["st"], ctx["memdir"], PROJ_P)


def edit_cite(ctx):
    p = ctx["proj"] / "docs" / "cite.md"
    p.write_text(CITE_MD_EDITED)
    st_ = p.stat()
    os.utime(p, (st_.st_atime, st_.st_mtime + 5))


def purge_twin(ctx):
    st = ctx["st"]
    with st.with_partition(PROJ_P):
        row = st.get_entity("doc", MID)
        assert row is not None, "no twin to purge"
        return {"purged": st.purge_entity(row.id)}


def mention_doc(ctx):
    p = ctx["proj"] / "docs" / "mention.md"
    p.write_text(MENTION_MD)
    with ctx["st"].with_partition(PROJ_P):
        return ingest_gmd_paths(ctx["st"], [p], project_root=ctx["proj"])


def merge_mem_into_proj(ctx):
    return ctx["st"].merge_partition(MEM_P, PROJ_P)


ROUTES = (("ingest-gmd", doc), ("sync", syn))

for rname, rfn in ROUTES:
    run_case(f"C1a same partition, doc({rname}) then bridge->{PROJ_P}",
             [(f"doc {rname}", rfn), ("bridge -> proj", br_proj)])
    run_case(f"C1b same partition, bridge->{PROJ_P} then doc({rname})",
             [("bridge -> proj", br_proj), (f"doc {rname}", rfn)])
    run_case(f"C2a cross partition, doc({rname}) then bridge->{MEM_P}",
             [(f"doc {rname}", rfn), ("bridge -> memory-proj", br_mem),
              (f"doc {rname} again (unchanged)", rfn),
              ("edit cite", edit_cite), (f"doc {rname} after edit", rfn)])
    run_case(f"C2b cross partition, bridge->{MEM_P} then doc({rname})",
             [("bridge -> memory-proj", br_mem), (f"doc {rname}", rfn)])
    run_case(f"C2c cross partition + same-named concept in proj, doc({rname})",
             [("bridge -> memory-proj", br_mem), ("mention doc (prose token)", mention_doc),
              (f"doc {rname}", rfn)])
    run_case(f"C2e cross partition, doc({rname}) pending, THEN a same-named concept appears",
             [(f"doc {rname}", rfn), ("bridge -> memory-proj", br_mem),
              ("mention doc (prose token)", mention_doc),
              (f"doc {rname} again (unchanged)", rfn),
              ("edit cite", edit_cite), (f"doc {rname} after edit", rfn)])
    run_case(f"C2d cross partition, then merge {MEM_P} into {PROJ_P} (Q9), doc({rname})",
             [(f"doc {rname}", rfn), ("bridge -> memory-proj", br_mem),
              ("merge memory-proj -> proj", merge_mem_into_proj),
              ("bridge -> proj (memory unchanged)", br_proj)])
    # case 3: the bug-220 twin
    run_case(f"C3a twin, same partition: twin, doc({rname}), bridge->{PROJ_P} (purges twin)",
             [("twin walk (doc walk over memdir)", twin), (f"doc {rname}", rfn),
              ("bridge -> proj", br_proj), (f"doc {rname} again (unchanged)", rfn),
              ("edit cite", edit_cite), (f"doc {rname} after edit", rfn)])
    run_case(f"C3b twin, same partition: doc({rname}) first, then twin, then bridge->{PROJ_P}",
             [(f"doc {rname}", rfn), ("twin walk", twin), ("bridge -> proj", br_proj)])
    run_case(f"C3c twin in {PROJ_P}, memory in {MEM_P}: twin, doc({rname}), bridge, purge twin",
             [("twin walk", twin), (f"doc {rname}", rfn), ("bridge -> memory-proj", br_mem),
              ("purge_entity(twin)", purge_twin), (f"doc {rname} again (unchanged)", rfn),
              ("edit cite", edit_cite), (f"doc {rname} after edit", rfn)])
    run_case(f"C3d twin in {PROJ_P}, memory in {MEM_P}: bridge first, then twin, doc({rname})",
             [("bridge -> memory-proj", br_mem), ("twin walk", twin),
              (f"doc {rname}", rfn)])


# case 5: cross store -- the memory in a second store (the global ~/.refmatrix model)
def cross_store(order: str):
    print(f"\n=== C5 cross store ({order})")
    st, proj, memdir = fresh("C5")
    groot = Path(os.environ["HOME"]) / ".refmatrix"
    groot.mkdir(exist_ok=True)
    g = Store(groot, partition="global")
    g.init()
    try:
        steps = [("doc ingest-gmd (project store)", lambda: doc_route(st, proj)),
                 ("bridge -> global store", lambda: bridge(g, memdir, "global"))]
        if order == "memory first":
            steps.reverse()
        for name, fn in steps:
            fn()
            print(f"  step: {name}")
            state(st, f"project store after: {name}")
            state(g, f"global store after: {name}")
    finally:
        st.close()
        g.close()


cross_store("doc first")
cross_store("memory first")

print(f"\nthrowaway root: {BASE}")
if os.environ.get("M2_KEEP") != "1":
    shutil.rmtree(BASE)
    print("removed")
```

## Probe script: the real `rmx` entry point, no daemon {#script-cli}

Run:
`env -u REFMATRIX_ROOT HF_HUB_OFFLINE=1 /Users/tholley/claude_tools/refmatrix/.venv-eval/bin/python -I probe_m2_cli.py`.

```python
"""probe-m2 CLI cross-check: the same question through the real `rmx` click entry point
(in-process branch: no daemon on the throwaway root), memdir at a real-shaped
`$HOME/.claude/projects/<slug>/memory` path. Throwaway HOME, REFMATRIX_ROOT unset.

  env -u REFMATRIX_ROOT HF_HUB_OFFLINE=1 \
    /Users/tholley/claude_tools/refmatrix/.venv-eval/bin/python -I probe_m2_cli.py
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

assert "REFMATRIX_ROOT" not in os.environ
CLONE = Path("/Volumes/littlebig/refmatrix-probe-m2")
PY = "/Users/tholley/claude_tools/refmatrix/.venv-eval/bin/python"
BASE = Path(tempfile.mkdtemp(prefix="m2c", dir="/tmp")).resolve()
HOME = BASE / "h"
HOME.mkdir()
os.environ["HOME"] = str(HOME)
sys.path.insert(0, str(CLONE / "src"))
from refmatrix.store import Store  # noqa: E402
from refmatrix.ingest_gmd import collect_gmd_files  # noqa: E402

MID = "feedback_probe_target"
MEM_MD = (f'---\ngmd: "0.1"\nid: {MID}\ntitle: "Probe target memory"\ntags: [feedback, probe]\n'
          f'metadata:\n  node_type: memory\n  type: feedback\n---\n\n'
          f'# Probe target memory {{#root}}\n\nThe rule body.\n')
CITE_MD = ('---\ngmd: "0.1"\nid: cite-doc\ntitle: "Citing document"\ntags: [t]\n---\n\n'
           '# Citing document {#root}\n\nIntro.\n\n'
           f'rel: related-to -> [[{MID}]]\n')


def setup(name: str, legacy_mem_partition: bool):
    proj = BASE / name / "proj"
    (proj / "docs").mkdir(parents=True)
    (proj / "docs" / "cite.md").write_text(CITE_MD)
    root = proj / ".refmatrix"
    root.mkdir()
    slug = "-" + str(proj).strip("/").replace("/", "-")
    memdir = HOME / ".claude" / "projects" / slug / "memory"
    memdir.mkdir(parents=True)
    (memdir / f"{MID}.md").write_text(MEM_MD)
    st = Store(root)
    st.init()
    if legacy_mem_partition:
        with st.with_partition("memory-proj"):
            pass  # the row alone makes verbs.memory_partition answer memory-proj
    st.close()
    return proj, root, memdir


def rmx(proj: Path, *args: str) -> None:
    env = {k: v for k, v in os.environ.items() if k != "REFMATRIX_ROOT"}
    env["PYTHONPATH"] = str(CLONE / "src")
    env["HOME"] = str(HOME)
    r = subprocess.run([PY, "-c", "from refmatrix.cli import main; main()", *args],
                       cwd=proj, env=env, capture_output=True, text=True, timeout=600)
    out = (r.stdout + r.stderr).strip().splitlines()
    print(f"  $ rmx {' '.join(args)}  -> exit {r.returncode}")
    for ln in out[-6:]:
        print(f"      | {ln[:160]}")


def edit(proj: Path) -> None:
    p = proj / "docs" / "cite.md"
    p.write_text(CITE_MD.replace("Intro.", "Intro, edited."))
    st_ = p.stat()
    os.utime(p, (st_.st_atime, st_.st_mtime + 5))
    print("  (edited docs/cite.md)")


def show(root: Path, note: str) -> None:
    st = Store(root, read_only=True)
    try:
        con = st._connect()
        pn = dict(con.execute("SELECT id, name FROM partitions").fetchall())
        rows = [f"#{a} {b}:{c} @{pn.get(d)}" for a, b, c, d in con.execute(
            "SELECT id, kind, name, partition_id FROM entities WHERE name=? ORDER BY id",
            (MID,)).fetchall()]
        lid = con.execute("SELECT id FROM linkage_types WHERE name='related-to'").fetchone()
        edges = [] if not lid else [
            f"{a}:{b} -> #{c} {d}:{e} @{pn.get(f)}" for a, b, c, d, e, f in con.execute(
                "SELECT s.kind, s.name, t.id, t.kind, t.name, t.partition_id FROM entity_links el "
                "JOIN entities s ON s.id=el.concept_id JOIN entities t ON t.id=el.entity_id "
                "WHERE el.linkage_id=?", (lid[0],)).fetchall()]
        pend = [f"{pn.get(a)}: {b} -> {c}" for a, b, c in con.execute(
            "SELECT pr.partition_id, s.name, pr.target_name FROM pending_refs pr "
            "LEFT JOIN entities s ON s.id=pr.source_id").fetchall()]
    finally:
        st.close()
    print(f"    [{note}] rows={rows or 'none'}\n      edges={edges or 'none'}\n"
          f"      pending={pend or 'none'}")


print(f"doc walk over a real-shaped memdir collects: "
      f"{len(collect_gmd_files([HOME / '.claude' / 'projects']))} file(s) (pre-setup: 0 expected)")

print("\n=== CLI C2a: cross partition (memory-proj row exists), doc first")
proj, root, memdir = setup("x2", legacy_mem_partition=True)
print(f"  doc walk over {memdir.relative_to(HOME)} collects "
      f"{[p.name for p in collect_gmd_files([memdir])]}")
rmx(proj, "ingest-gmd", "docs/cite.md"); show(root, "after doc ingest-gmd")
rmx(proj, "ingest-gmd", "--as-memory", str(memdir)); show(root, "after bridge")
rmx(proj, "sync", "-f", "docs/cite.md"); show(root, "after sync (unchanged citer)")
edit(proj); rmx(proj, "sync", "-f", "docs/cite.md"); show(root, "after edit + sync")

print("\n=== CLI C3a: twin, same partition (no memory-proj row): twin, doc, bridge")
proj, root, memdir = setup("x3", legacy_mem_partition=False)
rmx(proj, "ingest-gmd", str(memdir)); show(root, "after doc walk over memdir (twin)")
rmx(proj, "ingest-gmd", "docs/cite.md"); show(root, "after doc ingest-gmd")
rmx(proj, "ingest-gmd", "--as-memory", str(memdir)); show(root, "after bridge (purges twin)")
rmx(proj, "ingest-gmd", "docs/cite.md"); show(root, "after doc ingest-gmd again (unchanged)")
rmx(proj, "sync", "-f", "docs/cite.md"); show(root, "after sync (unchanged)")
edit(proj); rmx(proj, "sync", "-f", "docs/cite.md"); show(root, "after edit + sync")

print(f"\nthrowaway root: {BASE}")
if os.environ.get("M2_KEEP") != "1":
    shutil.rmtree(BASE)
    print("removed")
```
