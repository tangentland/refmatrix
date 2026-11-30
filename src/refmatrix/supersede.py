"""Superseded memories on the push channels: deliver the live successor (bug-325, Q88 = a, L254).

Why (2026-11-25): M4 measured the logged product path and found 4.7% of memory deliveries were
already superseded when delivered (20.3% only amended), and 19.4% of the queries that delivered
memories carried at least one superseded memory. No injection path read the `supersedes` edge;
`brief.py` was its only reader. GMD says a superseded node is history: it is loaded only as
context for the node that replaces it (`docs/gmd/SPEC.md`, `rel: supersedes`).

What this module does, for the hook channels that push memories (`HOOK_CHANNELS`:
`scan_prompt`, `prompt_recall`, `session_start`):

1. A memory that is the target of a `supersedes` edge (its row, its `#root` or any section
   `X#<anchor>` of it) is replaced by its live successor(s); a chain is followed to its heads
   (A <- B <- C delivers C; two successors deliver both). A cycle is a loud error, said once
   per call, and the original is delivered rather than nothing. In scan-prompt's TYPED groups
   (an edge the graph holds for the original) the original stays, with `superseded by:`.
2. The successor is deduplicated against the payload: when it is already there, the superseded
   memory is only dropped.
3. A memory that is the target of an `amends` edge is still delivered, with one line naming its
   amendment(s) by id (`amended_by`).
4. The delivered row/entry carries `superseded` (the retrieved memory's id), which the recall
   events writer logs, so U1's and 21.1's readers still see what was retrieved.

Pull calls (`rmx context <name>`, `rmx memory get <name>`, MCP and interactive recall) never come
here: an agent that asks for a memory by name gets that memory.

THE EDGE SHAPE. `ingest_gmd` writes `rel: <verb> -> [[target]]` as `store.link(verb, src,
target)`, i.e. `entity_links(concept_id=src, entity_id=target)`. The source is the successor's
memory row (the root mirror) and/or its `#anchor` concept node; the target is the old memory row,
or its `<id>#root` concept when the link was written anchored. Both ends are mapped to memory rows
here: a source `X#<any>` is memory `X` (the doc that says it supersedes), a target `X#root` is
memory `X` (a target `X#section` supersedes a section, not the memory, and is not followed). The
relational `entity_links` shadow is read rather than the per-partition bitmap fragment: entity ids
are global, so one query serves a store bound to any partition (scan-prompt reads the project
partition, a legacy store keeps memories in `memory-<project>`)."""
from __future__ import annotations

from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:
    from refmatrix.store import Store

# The channels whose memory legs honour `supersedes` / `amends` (bug-325 #fix): the three hook
# entry points that push memories (session_start added by the lead's ruling on bsd-325 r1 S1:
# Q88 reads "through the hook entry points"). Pull channels (`context`, `recall`, an MCP call
# with no channel) are deliberately absent (#fix-list item 5).
HOOK_CHANNELS = frozenset({"scan_prompt", "prompt_recall", "session_start"})

# Groups whose entries are associations, not claims (bsd-325 r1 B1): a term mentions the entry,
# the content ranker or the seeded walk reached it. Substituting the successor there states
# nothing false. A typed group (contradicts, depends-on, part-of, denotes, related-to,
# supersedes, ...) states an edge the graph holds for THAT memory; swapping its successor in
# claimed 111 edges that do not exist on a copy of the live catalog, so a typed entry keeps the
# original and gains a `superseded by:` line instead.
UNTYPED_GROUPS = frozenset({"mentions", "content", "lead", "walk"})

# The least budget left for prompt_recall's supersede read (bsd-325 r1 S2): one 0.5 s ping plus
# a read-only open and the ~100 ms view load (measured on a copy of the live catalog). With less
# left the step is skipped, said and counted rather than run past the hook's `--timeout`.
MIN_BUDGET_S = 1.0

_VERBS = ("supersedes", "amends")


def memory_edges(store: "Store", verbs, *, target_memory: bool = True,
                 pending: bool = False, partition_id: "int | None" = None):
    """THE mapping from a GMD edge to memory rows (bug-325; L372: the memory index reads edges
    through it, never through a second parse). Returns `(edges, names, skipped)`: `edges` is
    `[(source memory id, target, verb)]`, `names` maps every memory id it resolved to its name,
    `skipped` counts the edges whose source or target is neither a memory row nor a node of one.

    A source `X#<any anchor>` is memory `X` (the doc that states the edge). With
    `target_memory`, a target is a memory row or `X#root` (memory `X`); a target SECTION
    `X#<anchor>` names a section, not the memory, and is skipped. Without it (an `encoded-as`
    edge names a unit, not a memory) the target is the target entity's name, as written. A
    memory's edge to itself (its root mirror) is dropped, not counted. Endpoint names resolve
    in the endpoint's own partition.

    `pending` (with `target_memory=False` only) adds the `rel:` lines whose target never
    resolved to an entity -- the bridge keeps those in `pending_refs` (bug-216 R10) -- with the
    target name as written: a unit an `encoded-as` edge names is no ingested doc (task 26.7).

    `partition_id` (bsd-267 M3, bug-427) reads ONE partition's MEMORY edges: the source is a
    memory row of that partition or a node of one, and with `target_memory` so is the target
    memory. Anything else is out of scope, not skipped, so `skipped` counts only a memory's own
    `rel:` lines whose target maps to no memory (a section, a doc, an unresolved name). The
    memory index keys its no-line set by memory NAME, so an unscoped read let a same-named
    memory superseded in another partition take this one's line. The push channels keep the
    unscoped read (entity ids are global; scan-prompt reads a store bound to any partition).

    Three statements, whatever the corpus (bsd-267 B1 / S3, bug-424): the edges with both
    endpoints joined, the pending lines with their source, and the memory rows an anchored
    endpoint names. It issued one `IN` lookup per 500 endpoint ids -- about 1.8 s for the
    memory index's 32k `rel` edges on a copy of the live catalog, under the daemon's writer
    lock on the bridge path and its mirror lock on save-state's."""
    verbs = tuple(verbs)
    if not verbs:
        return [], {}, 0
    marks = ",".join("?" for _ in verbs)
    scope, scope_args = ("", []) if partition_id is None else (
        " AND s.partition_id = ? AND (s.kind = 'memory' OR strpos(s.name, '#') > 0)",
        [int(partition_id)])
    rows = store._read().execute(
        "SELECT el.concept_id AS src, el.entity_id AS tgt, lt.name AS verb, "
        "s.kind AS sk, s.name AS sn, s.partition_id AS sp, "
        "t.kind AS tk, t.name AS tn, t.partition_id AS tp "
        "FROM entity_links el JOIN linkage_types lt ON lt.id = el.linkage_id "
        "LEFT JOIN entities s ON s.id = el.concept_id "
        "LEFT JOIN entities t ON t.id = el.entity_id "
        f"WHERE lt.name IN ({marks}){scope}", [*verbs, *scope_args]).fetchall()
    pend = []
    if pending and not target_memory:
        pend = store._read().execute(
            "SELECT pr.source_id AS src, pr.target_name AS tgt, pr.linkage AS verb, "
            "s.kind AS sk, s.name AS sn, s.partition_id AS sp "
            "FROM pending_refs pr LEFT JOIN entities s ON s.id = pr.source_id "
            f"WHERE pr.linkage IN ({marks}){scope}", [*verbs, *scope_args]).fetchall()
    if not rows and not pend:
        return [], {}, 0
    ents: dict[int, tuple[str, str, int]] = {}
    for r in (*rows, *pend):
        if r["sk"] is not None:
            ents[int(r["src"])] = (r["sk"], r["sn"], int(r["sp"]))
    for r in rows:
        if r["tk"] is not None:
            ents[int(r["tgt"])] = (r["tk"], r["tn"], int(r["tp"]))
    # Anchored endpoints name their doc (`X#anchor`): resolve every such X to the memory row of
    # that name in the endpoint's own partition, from one read of the memory rows.
    mem_of: dict[tuple[str, int], int] = {}
    if any(k != "memory" and "#" in n for k, n, _p in ents.values()):
        q, a = (("SELECT id, name, partition_id FROM entities WHERE kind='memory'", [])
                if partition_id is None else
                ("SELECT id, name, partition_id FROM entities "
                 "WHERE kind='memory' AND partition_id = ?", [int(partition_id)]))
        for r in store._read().execute(q, a).fetchall():
            mem_of[(r["name"], int(r["partition_id"]))] = int(r["id"])
    names: dict[int, str] = {}
    part_of: dict[int, int] = {}

    def memory(eid: int, *, source: bool) -> "int | None":
        e = ents.get(eid)
        if e is None:
            return None
        kind, name, part = e
        if kind == "memory":
            names[eid] = name
            part_of[eid] = part
            return eid
        if "#" not in name:
            return None
        base, anchor = name.split("#", 1)
        if not source and anchor != "root":
            return None
        mid = mem_of.get((base, part))
        if mid is not None:
            names[mid] = base
            part_of[mid] = part
        return mid

    edges: list = []
    skipped = 0
    for r in rows:
        src = memory(int(r["src"]), source=True)
        if src is None and partition_id is not None:
            continue                  # a doc's node, not a memory's: out of scope
        if target_memory:
            tgt = memory(int(r["tgt"]), source=False)
        else:
            e = ents.get(int(r["tgt"]))
            tgt = e[1] if e is not None else None
        if src is None or tgt is None:
            skipped += 1
            continue
        if src == tgt:
            continue                  # the root mirror of a memory's own edge
        if (partition_id is not None and target_memory
                and part_of.get(tgt) != int(partition_id)):
            continue                  # a memory of another partition: out of scope
        edges.append((src, tgt, r["verb"]))
    for r in pend:
        src = memory(int(r["src"]), source=True)
        if src is None and partition_id is not None:
            continue                  # a doc's node, not a memory's: out of scope
        if src is None or not r["tgt"]:
            skipped += 1
            continue
        edges.append((src, str(r["tgt"]), r["verb"]))
    return edges, names, skipped


def encoded_as(store: "Store", *, partition_id: "int | None" = None) -> "dict[str, str]":
    """`{memory name: unit}` for every memory with its own `rel: encoded-as -> [[unit]]` edge
    (ADR 0007 #memory-index: a memory encoded as a unit has no index line), through
    `memory_edges`. Two units for one memory name both, sorted. `partition_id` reads one
    partition's edges (bug-427)."""
    return encoded_as_counted(store, partition_id=partition_id)[0]


def encoded_as_counted(store: "Store", *, partition_id: "int | None" = None
                       ) -> "tuple[dict[str, str], int]":
    """`encoded_as` and the count of `encoded-as` edges mapped to no memory (bug-427: the
    memory index reports it rather than discarding it)."""
    edges, names, skipped = memory_edges(store, ("encoded-as",), target_memory=False,
                                         pending=True, partition_id=partition_id)
    out: dict[str, set] = {}
    for src, unit, _verb in edges:
        out.setdefault(names[src], set()).add(str(unit).split("#", 1)[0])
    return {k: ", ".join(sorted(v)) for k, v in out.items()}, skipped


class _Cycle(Exception):
    pass


class SupersedeView:
    """The `supersedes` / `amends` edges between memory rows of one store, read once.

    `heads_of(mid)` follows every successor chain to its live heads; `amended_by(mid)` names
    the amendments. Cycles found while resolving are collected in `cycles` (one entry per
    distinct cycle) for the caller to say once. `skipped_endpoints` counts the edges whose
    source or target is not a memory row nor a node of one (bsd-325 r1 M3)."""

    def __init__(self, store: "Store", *, partition_id: "int | None" = None) -> None:
        self.succ: dict[int, set[int]] = {}
        self.amenders: dict[int, set[int]] = {}
        self.names: dict[int, str] = {}
        self.by_name: dict[str, int] = {}
        self.cycles: list[frozenset] = []
        self.skipped_endpoints = 0
        self._said: set[frozenset] = set()
        self._load_edges(store, partition_id)

    def _load_edges(self, store: "Store", partition_id: "int | None") -> None:
        edges, names, skipped = memory_edges(store, _VERBS, partition_id=partition_id)
        self.names.update(names)
        self.skipped_endpoints += skipped
        for src, tgt, verb in edges:
            (self.succ if verb == "supersedes" else self.amenders) \
                .setdefault(tgt, set()).add(src)
        self.by_name = {n: i for i, n in self.names.items()}

    def __bool__(self) -> bool:
        return bool(self.succ or self.amenders)

    def name(self, mid: int) -> str:
        return self.names.get(mid, str(mid))

    def heads_of(self, mid: int) -> "list[int] | None":
        """Every live head reachable from `mid` through `supersedes` (a memory with two
        successors has two heads; bsd-325 r1 M2: an entity id is not a date, so none is
        "newer"), in name order. None when `mid` is not superseded, or when any chain from it
        cycles (the original is then delivered; the cycle is recorded once)."""
        if mid not in self.succ:
            return None
        heads: list[int] = []
        seen: set[int] = {mid}

        def walk(n: int, path: "list[int]") -> None:
            for nxt in sorted(self.succ.get(n, ())):
                if nxt in path:
                    cyc = frozenset(path[path.index(nxt):])
                    if cyc not in self._said:
                        self._said.add(cyc)
                        self.cycles.append(cyc)
                    raise _Cycle
                if nxt in seen:
                    continue
                seen.add(nxt)
                if self.succ.get(nxt):
                    walk(nxt, path + [nxt])
                else:
                    heads.append(nxt)
        try:
            walk(mid, [mid])
        except _Cycle:
            return None
        return sorted(heads, key=self.name)

    def amended_by(self, mid: int) -> "list[str]":
        return sorted(self.name(a) for a in self.amenders.get(mid, ()))

    def cycle_lines(self) -> "list[str]":
        return [f"supersedes cycle among {', '.join(sorted(self.name(m) for m in c))}; "
                f"delivered the original (bug-325)" for c in self.cycles]

    def target(self, ent) -> "tuple[int | None, bool]":
        """(the memory `ent` is, or is a node of, when that memory has supersede/amend edges;
        whether `ent` is the WHOLE memory: its row or its `#root`, not a section)."""
        if ent.kind == "memory":
            return (ent.id if ent.id in self.names else None), True
        base, sep, anchor = ent.name.partition("#")
        if not sep:
            # A path-less concept named after a memory (minted by a plain `[[X]]`) denotes it
            # (bug-216 R7(b)): a prompt that names the memory reaches it this way.
            return self.by_name.get(base), True
        return self.by_name.get(base), anchor == "root"


def apply_to_rows(view: SupersedeView, rows: "list[dict]",
                  fetch: "Callable[[int], dict | None]", warnings: "list[str]") -> "tuple[list[dict], dict]":
    """A hook recall's final rows with every superseded PROJECT row replaced by its live heads
    (fetched by `fetch(id)` from the same store the view read), each head dropped when it is
    already in the rows (the superseded row then only dropped), and every amended row carrying
    `amended_by`. Global rows are left as they are: the view reads the project store, whose
    edges cannot name a global row. Returns `(rows, stats)`; a cycle is a `warnings` line."""
    stats = {"substituted": 0, "dropped": 0, "cycles": 0, "skipped_endpoints": 0}
    present = {int(r["id"]) for r in rows if r.get("id") is not None
               and (r.get("scope") or "project") == "project"}
    out: list[dict] = []

    def amended(row: dict) -> dict:
        amends = view.amended_by(int(row["id"]))
        return {**row, "amended_by": amends} if amends else row

    for r in rows:
        rid = r.get("id")
        if rid is None or (r.get("scope") or "project") != "project":
            out.append(r)
            continue
        heads = view.heads_of(int(rid))
        if heads is None:
            out.append(amended(r))
            continue
        new = [h for h in heads if h not in present]
        if not new:
            stats["dropped"] += 1
            continue
        for h in new:
            # `h` is a memory row of the snapshot the view was read from (`fetch` reads the
            # same handle), so it resolves.
            m = fetch(h)
            out.append(amended({**{k: v for k, v in r.items() if k not in m}, **m,
                                "scope": r.get("scope") or "project",
                                "superseded": r.get("name")}))
            present.add(h)
        stats["substituted"] += 1
    stats["cycles"] = len(view.cycles)
    stats["skipped_endpoints"] = view.skipped_endpoints
    warnings.extend(view.cycle_lines())
    return out, stats


def live_rows(read: "Callable[[Callable], dict]", rows: "list[dict]",
              warnings: "list[str]", left_s: "float | None") -> "tuple[list[dict], dict]":
    """`apply_to_rows` on the store `read(fn)` hands `fn` (the verb's snapshot, the CLI's
    replica), inside the hook's `--timeout`: with less than `MIN_BUDGET_S` of it left
    (`left_s`; None = no budget) the step is not run (bsd-325 r1 S2, c1 MEH: the replica path
    had no check). A skip, for want of budget or because the read failed, leaves the rows as
    retrieved and is SAID in `warnings` (stderr on the hook) and COUNTED (`skipped: 1`, which
    the CLI writes on the call's query.log row): CLAUDE.md #no-silent-failures."""
    if left_s is not None and left_s < MIN_BUDGET_S:
        warnings.append(f"supersede check skipped ({left_s:.2f}s left of the recall budget, "
                        f"needs {MIN_BUDGET_S:g}s); delivered rows as retrieved (bug-325)")
        return rows, {"skipped": 1}
    try:
        res = read(lambda s: dict(zip(("rows", "stats"), apply_to_rows(
            SupersedeView(s), rows, s.get_memory, warnings))))
    except Exception as e:  # noqa: BLE001 -- said in `warnings` and counted, not raised: a
        # recall that found memories still answers; the skip is never silent.
        warnings.append(f"supersede check skipped ({type(e).__name__}: {e}); delivered rows "
                        f"as retrieved (bug-325)")
        return rows, {"skipped": 1}
    return res["rows"], res["stats"]


def _head_entity(store: "Store", view: SupersedeView, head: int, *, node: bool):
    """The entity a substituted entry shows: the head's memory row for a memory-row entry, the
    head's `#root` node for a node entry (`X#root` or a section `X#<anchor>`, bsd-325 r1 B2),
    else its row when it has no `#root` node in this partition."""
    if node:
        ent = store.get_entity("concept", f"{view.name(head)}#root")
        if ent is not None:
            return ent
    return store.get_entity_by_id(head)


def apply_to_bundle(view: SupersedeView, store: "Store", bundle) -> "dict":
    """scan-prompt, one bundle (bsd-325 r1 B1, B2, S3, M2):

    - an entry in an UNTYPED group that is a superseded memory, its `#root` or any section
      `X#<anchor>` of it is replaced by an entry for each live head (the head's row for a row,
      its `#root` for a node), and dropped when every head is already an entry of the bundle
      or its anchor (no bundle lists itself; earlier sections are the caller's cross-section
      dedup, which keys on the head's name once substituted);
    - an entry in a TYPED group keeps the original and gains `superseded_by` (the edge is the
      original's; the successor does not hold it);
    - a whole memory (row or `#root`) that is amended gains `amended_by`;
    - the anchor gets the same pointers (a prompt that names a memory gets that memory, with
      the line an entry would carry).

    Returns the counts."""
    from refmatrix.context import ContextEntry
    stats = {"substituted": 0, "dropped": 0, "marked": 0}
    if not view:
        return stats
    a = bundle.anchor
    keys = {e.entity.name.removesuffix("#root") for es in bundle.groups.values() for e in es}
    if a is not None:
        keys.add(a.name.removesuffix("#root"))
        mid, whole = view.target(a)
        if mid is not None:
            heads = view.heads_of(mid)
            if heads:
                bundle.anchor_superseded_by = [view.name(h) for h in heads]
                stats["marked"] += 1
            elif whole and view.amended_by(mid):
                bundle.anchor_amended_by = view.amended_by(mid)
    for ln in list(bundle.groups):
        typed = ln not in UNTYPED_GROUPS
        kept = []
        for e in bundle.groups[ln]:
            mid, whole = view.target(e.entity)
            if mid is None:
                kept.append(e)
                continue
            heads = view.heads_of(mid)
            if heads is None:
                if whole and view.amended_by(mid):
                    e.amended_by = view.amended_by(mid)
                kept.append(e)
                continue
            if typed:
                e.superseded_by = [view.name(h) for h in heads]
                stats["marked"] += 1
                kept.append(e)
                continue
            new = [h for h in heads if view.name(h) not in keys]
            if not new:
                stats["dropped"] += 1
                continue
            for h in new:
                # `h` is a memory row of the store the view was read from, so it resolves.
                body = store.get_memory(h)["content"] if e.body else None
                ne = ContextEntry(entity=_head_entity(store, view, h,
                                                      node=e.entity.kind != "memory"),
                                  linkage=e.linkage, weight=e.weight, body=body,
                                  superseded=view.name(mid))
                if view.amended_by(h):
                    ne.amended_by = view.amended_by(h)
                keys.add(view.name(h))
                kept.append(ne)
            stats["substituted"] += 1
        if kept:
            bundle.groups[ln] = kept
        else:
            del bundle.groups[ln]
    return stats
