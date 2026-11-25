"""Superseded memories on the push channels: deliver the live successor (bug-325, Q88 = a, L254).

Why (2026-11-25): M4 measured the logged product path and found 4.7% of memory deliveries were
already superseded when delivered (20.3% only amended), and 19.4% of the queries that delivered
memories carried at least one superseded memory. No injection path read the `supersedes` edge;
`brief.py` was its only reader. GMD says a superseded node is history: it is loaded only as
context for the node that replaces it (`docs/gmd/SPEC.md`, `rel: supersedes`).

What this module does, for the two hook channels that inject memories on every prompt
(`scan_prompt` and `prompt_recall`; `HOOK_CHANNELS`):

1. A memory that is the target of a `supersedes` edge is replaced by its live successor; a chain
   is followed to its head (A <- B <- C delivers C). A cycle is a loud error, said once per call,
   and the original is delivered rather than nothing.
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

import sys
from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:
    from refmatrix.store import Store

# The channels whose memory legs honour `supersedes` / `amends` (bug-325 #fix). Pull channels
# (`context`, `recall`, an MCP call with no channel) are deliberately absent (#fix-list item 5).
HOOK_CHANNELS = frozenset({"scan_prompt", "prompt_recall"})

_VERBS = ("supersedes", "amends")


class SupersedeView:
    """The `supersedes` / `amends` edges between memory rows of one store, read once.

    `head_of(mid)` follows the successor chain; `amended_by(mid)` names the amendments. Cycles
    found while resolving are collected in `cycles` (one entry per distinct cycle) and said on
    stderr ONCE each by `say_cycles`."""

    def __init__(self, store: "Store") -> None:
        self.succ: dict[int, set[int]] = {}
        self.amenders: dict[int, set[int]] = {}
        self.names: dict[int, str] = {}
        self.by_name: dict[str, int] = {}
        self.cycles: list[frozenset] = []
        self._said: set[frozenset] = set()
        self._load(store)

    def _load(self, store: "Store") -> None:
        marks = ",".join("?" for _ in _VERBS)
        edges = store._read().execute(
            "SELECT el.concept_id AS src, el.entity_id AS tgt, lt.name AS verb "
            "FROM entity_links el JOIN linkage_types lt ON lt.id = el.linkage_id "
            f"WHERE lt.name IN ({marks})", _VERBS).fetchall()
        if not edges:
            return
        ids = sorted({int(r["src"]) for r in edges} | {int(r["tgt"]) for r in edges})
        ents: dict[int, tuple[str, str, int]] = {}
        for i in range(0, len(ids), 500):
            chunk = ids[i:i + 500]
            q = ",".join("?" for _ in chunk)
            for r in store._read().execute(
                    f"SELECT id, kind, name, partition_id FROM entities WHERE id IN ({q})",
                    chunk).fetchall():
                ents[int(r["id"])] = (r["kind"], r["name"], int(r["partition_id"]))
        # Anchored endpoints name their doc (`X#anchor`): resolve every such X to the memory row
        # of that name in the endpoint's own partition, in one query.
        bases = sorted({n.split("#", 1)[0] for k, n, _p in ents.values()
                        if k != "memory" and "#" in n})
        mem_of: dict[tuple[str, int], int] = {}
        for i in range(0, len(bases), 500):
            chunk = bases[i:i + 500]
            q = ",".join("?" for _ in chunk)
            for r in store._read().execute(
                    "SELECT id, name, partition_id FROM entities "
                    f"WHERE kind='memory' AND name IN ({q})", chunk).fetchall():
                mem_of[(r["name"], int(r["partition_id"]))] = int(r["id"])

        def memory(eid: int, *, source: bool) -> "int | None":
            e = ents.get(eid)
            if e is None:
                return None
            kind, name, part = e
            if kind == "memory":
                self.names[eid] = name
                return eid
            if "#" not in name:
                return None
            base, anchor = name.split("#", 1)
            if not source and anchor != "root":
                return None
            mid = mem_of.get((base, part))
            if mid is not None:
                self.names[mid] = base
            return mid

        for r in edges:
            src = memory(int(r["src"]), source=True)
            tgt = memory(int(r["tgt"]), source=False)
            if src is None or tgt is None or src == tgt:
                continue
            (self.succ if r["verb"] == "supersedes" else self.amenders) \
                .setdefault(tgt, set()).add(src)
        self.by_name = {n: i for i, n in self.names.items()}

    def __bool__(self) -> bool:
        return bool(self.succ or self.amenders)

    def name(self, mid: int) -> str:
        return self.names.get(mid, str(mid))

    def head_of(self, mid: int) -> "int | None":
        """The live head of `mid`'s successor chain, or None when `mid` is not superseded or the
        chain cycles (the original is then delivered; the cycle is recorded once). Two
        successors of one memory: the newest row (highest id) is followed."""
        if mid not in self.succ:
            return None
        chain = [mid]
        cur = mid
        while self.succ.get(cur):
            nxt = max(self.succ[cur])
            if nxt in chain:
                cyc = frozenset(chain[chain.index(nxt):])
                if cyc not in self._said:
                    self._said.add(cyc)
                    self.cycles.append(cyc)
                return None
            chain.append(nxt)
            cur = nxt
        return cur

    def amended_by(self, mid: int) -> "list[str]":
        return sorted(self.name(a) for a in self.amenders.get(mid, ()))

    def cycle_lines(self) -> "list[str]":
        return [f"supersedes cycle among {', '.join(sorted(self.name(m) for m in c))}; "
                f"delivered the original (bug-325)" for c in self.cycles]


def apply_to_rows(view: SupersedeView, rows: "list[dict]",
                  fetch: "Callable[[int], dict | None]", warnings: "list[str]") -> "tuple[list[dict], dict]":
    """`prompt_recall`'s final rows with every superseded PROJECT row replaced by its live head
    (fetched by `fetch(id)` from the same store the view read), dropped when the head is already
    in the rows, and every amended row carrying `amended_by`. Global rows are left as they are:
    the view reads the project store, whose edges cannot name a global row. Returns `(rows,
    stats)`; a cycle or an unreadable successor is a `warnings` line, never silent."""
    stats = {"substituted": 0, "dropped": 0, "cycles": 0}
    present = {int(r["id"]) for r in rows if r.get("id") is not None
               and (r.get("scope") or "project") == "project"}
    out: list[dict] = []
    for r in rows:
        rid = r.get("id")
        if rid is None or (r.get("scope") or "project") != "project":
            out.append(r)
            continue
        row = r
        head = view.head_of(int(rid))
        if head is not None:
            if head in present:
                stats["dropped"] += 1
                continue
            m = fetch(head)
            if m is None:
                warnings.append(f"superseded memory {r.get('name')!r}: its successor "
                                f"{view.name(head)!r} (id {head}) is unreadable; delivered "
                                f"the original (bug-325)")
            else:
                row = {**{k: v for k, v in r.items() if k not in m}, **m,
                       "scope": r.get("scope") or "project", "superseded": r.get("name")}
                present.add(head)
                stats["substituted"] += 1
        amends = view.amended_by(int(row["id"]))
        if amends:
            row = {**row, "amended_by": amends}
        out.append(row)
    stats["cycles"] = len(view.cycles)
    warnings.extend(view.cycle_lines())
    return out, stats


def apply_to_bundle(view: SupersedeView, store: "Store", bundle) -> "dict":
    """scan-prompt: replace each group entry that is a superseded memory (or its `#root` twin)
    with an entry for its live head, drop it when the head is already an entry of the bundle
    (earlier sections are the caller's cross-section dedup, which keys on the head's name once
    substituted), and mark amended memories. The anchor is left alone: a prompt that NAMES a
    memory asked for that memory. Returns the counts."""
    from refmatrix.context import ContextEntry
    stats = {"substituted": 0, "dropped": 0}
    if not view:
        return stats

    def mid_of(ent) -> "int | None":
        if ent.kind == "memory":
            return ent.id if ent.id in view.names else None
        base, sep, anchor = ent.name.partition("#")
        return view.by_name.get(base) if sep and anchor == "root" else None

    keys = {e.entity.name.removesuffix("#root") for es in bundle.groups.values() for e in es}
    for ln in list(bundle.groups):
        kept = []
        for e in bundle.groups[ln]:
            mid = mid_of(e.entity)
            if mid is None:
                kept.append(e)
                continue
            head = view.head_of(mid)
            if head is not None:
                hname = view.name(head)
                if hname in keys:
                    stats["dropped"] += 1
                    continue
                ent = store.get_entity_by_id(head)
                if ent is None:
                    print(f"rmx scan-prompt: superseded memory {e.entity.name!r}: successor "
                          f"{hname!r} (id {head}) unreadable; delivered the original (bug-325)",
                          file=sys.stderr)
                else:
                    body = None
                    if e.body:
                        m = store.get_memory(head)
                        body = (m or {}).get("content")
                    e = ContextEntry(entity=ent, linkage=e.linkage, weight=e.weight, body=body,
                                     superseded=view.name(mid))
                    keys.add(hname)
                    stats["substituted"] += 1
                    mid = head
            amends = view.amended_by(mid)
            if amends:
                e.amended_by = amends
            kept.append(e)
        if kept:
            bundle.groups[ln] = kept
        else:
            del bundle.groups[ln]
    return stats
