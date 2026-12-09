"""Record protocol for parallel-parse ingest.

The single-threaded ingesters in ingest.py interleave file parsing
(regex / AST / line-walk) with Store mutations. That made the ingest
process CPU-bound on one core: parsing must hold the store lock
because the parser writes as it walks.

This module provides a recording surface that quacks like Store but
buffers every mutation into a plain-data IngestRecord. Workers build
records in parallel (no shared mutable state, no store lock); a
single applier thread later replays the record against the real
Store under the active transaction. Cross-record references that
need the real catalog (path resolution, ADR lookups) are encoded as
symbolic @-refs that the applier resolves at apply time.

Symbolic ref grammar:

  @doc                       this record's primary entity
  @sub:<kind>/<qname>        sub-entity created earlier in this record
  @concept:<name>            bare concept created earlier in this record
  @nsconcept:<ns>/<name>     namespaced concept created earlier
  @adr:<NNNN>                ADR by 4-digit number (resolved via map)
  @ref:<key>                 path-resolved ref (resolves at apply time)

Edge ops (link, weighted_link, evidence) use the ONE edge-record format of
`edge_records` (`linkage`, `c_kind`, `c`, `e_kind`, `e`, ...), the same fields facts.log
events carry; here `c` / `e` may still be symbolic @-refs and a kind is None until apply.

The record is intentionally JSON-friendly so it can pickle through a
ProcessPoolExecutor in the future. ThreadPoolExecutor is enough today
since regex + ast both release the GIL.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from refmatrix.edge_records import edge_event, edge_fields


@dataclass
class IngestRecord:
    """All store mutations captured from parsing one file, plus the
    metadata an applier needs to materialize them."""
    rel: str
    file_path: str
    mtime: float | None = None
    doc_kind: str = "doc"
    doc_meta: dict | None = None
    # Body for the file-level entity. Carried because the parallel-parse path
    # is the one that actually runs on a real ingest, and it used to drop the
    # `tldr` argument on the floor -- so a file could only ever be described
    # by its own path.
    doc_tldr: str | None = None
    # The `file` the record's evidence rows carry: the file's relpath. None means `rel`, which
    # is the relpath too, except for a GMD file, whose doc row is named by its `id:` (bug-334,
    # `ingest.markdown_doc_name`): there the doc name and the evidence key differ, and
    # `clear_record_output` must find the previous output by the evidence key.
    evidence_file: str | None = None
    # Order matters within each list — apply phase preserves it.
    sub_entities: list[dict] = field(default_factory=list)
    concepts: list[dict] = field(default_factory=list)
    ns_concepts: list[dict] = field(default_factory=list)
    ref_resolves: list[dict] = field(default_factory=list)
    ops: list[dict] = field(default_factory=list)


class RecordingStore:
    """Store-shaped recorder that buffers mutations into an IngestRecord
    instead of touching DuckDB. Worker threads use this; the real Store
    is reserved for the applier thread.

    Methods mirror the Store mutation surface used by the ingest
    helpers. All `_id` return values are symbolic strings (@doc, @sub,
    @concept, ...) rather than integers; helpers don't care because they
    treat the value as an opaque handle to thread through `link()` and
    `add_evidence()` calls."""

    def __init__(
        self,
        rel: str,
        file_path: str,
        mtime: float | None = None,
        doc_kind: str = "doc",
        doc_meta: dict | None = None,
    ):
        self.record = IngestRecord(
            rel=rel, file_path=file_path, mtime=mtime,
            doc_kind=doc_kind, doc_meta=doc_meta,
        )
        self._concept_set: set[str] = set()
        self._ns_set: set[tuple[str, str]] = set()
        self._sub_set: set[tuple[str, str]] = set()
        self._ref_counter = 0

    # ---- entity / concept registration ----------------------------------

    def upsert_entity(
        self,
        kind: str,
        name: str,
        path: str | None = None,
        tldr: str | None = None,
        meta: dict | None = None,
        protected: bool = False,
    ) -> str:
        if name == self.record.rel and kind == self.record.doc_kind:
            # doc-level entity already in the record header
            if meta is not None and self.record.doc_meta is None:
                self.record.doc_meta = meta
            if tldr and self.record.doc_tldr is None:
                self.record.doc_tldr = tldr
            return "@doc"
        key = (kind, name)
        if key not in self._sub_set:
            self.record.sub_entities.append({
                "kind": kind, "qname": name, "meta": meta, "tldr": tldr,
            })
            self._sub_set.add(key)
        return f"@sub:{kind}/{name}"

    def mark_tracked(self, path: str, mtime: float) -> None:
        # mtime is captured at record creation; the applier mark_tracks
        # using record.mtime. Re-calls are no-ops.
        if self.record.mtime is None:
            self.record.mtime = mtime

    def add_concept(
        self, name: str, description: str | None = None, protected: bool = False,
    ) -> str:
        if name not in self._concept_set:
            self.record.concepts.append({"name": name, "description": description})
            self._concept_set.add(name)
        return f"@concept:{name}"

    def add_namespaced_concept(
        self, ns: str, name: str, description: str | None = None,
        protected: bool = False,
    ) -> str:
        key = (ns, name)
        if key not in self._ns_set:
            self.record.ns_concepts.append({
                "ns": ns, "name": name, "description": description,
            })
            self._ns_set.add(key)
        return f"@nsconcept:{ns}/{name}"

    # ---- linkage ops ----------------------------------------------------

    def add_linkage_type(
        self, name: str, directed: bool = True,
        description: str | None = None,
    ) -> str:
        """Recorded, not applied. `Store.get_linkage_id` RAISES on an unknown
        verb rather than auto-creating one, so a record that links with a verb
        the store has never seen would fail at replay. Buffered as an op the
        applier replays BEFORE the link flush."""
        self.record.ops.append({
            "op": "add_linkage_type", "linkage": name,
            "directed": bool(directed), "description": description,
        })
        return name

    def link(
        self, linkage: str, c: str, e: str,
        weight: float | None = None, protect: bool = False,
    ) -> bool:
        self.record.ops.append(edge_event("link", linkage, None, c, None, e, weight=weight))
        return True

    def weighted_link(
        self, linkage: str, c: str, e: str, weight: float,
    ) -> bool:
        self.record.ops.append({
            "op": "weighted_link",
            **edge_fields(linkage, None, c, None, e, weight=weight),
        })
        return True

    def bulk_link(
        self, items: "list[tuple[str, str, str, float | None]]",
    ) -> int:
        """Recording mirror of `Store.bulk_link`. Each item is a
        `(linkage, concept_ref, entity_ref, weight)` tuple where the refs
        are the symbolic @-handles this recorder returns. Buffered as `link`
        ops so the applier replays them through one `deferred_links()` flush
        (which itself calls the real `bulk_link`) — same first-wins conflict
        semantics as the direct path."""
        for linkage, c, e, weight in items:
            self.record.ops.append(edge_event("link", linkage, None, c, None, e, weight=weight))
        return len(items)

    def add_evidence(
        self, linkage: str, c: str, e: str, *,
        file: str | None = None, line: int | None = None,
        span_end: int | None = None, detail: str | None = None,
    ) -> None:
        # `span_end` used to be accepted here and dropped; the shared edge format carries it.
        self.record.ops.append(edge_event(
            "evidence", linkage, None, c, None, e,
            file=file, line=line, span_end=span_end, detail=detail,
        ))

    # ---- deferred path resolution ---------------------------------------

    def register_ref_resolve(
        self, candidates: list[tuple[str, str]],
    ) -> str:
        """Record a list of (kind, name) lookup candidates. The applier
        tries each in order and binds the first hit to the returned
        @ref:<key> symbol. Use when a worker can't resolve a path until
        the real Store is available."""
        self._ref_counter += 1
        key = f"r{self._ref_counter}"
        self.record.ref_resolves.append({"key": key, "candidates": candidates})
        return f"@ref:{key}"

    # ---- Store-compat stubs used by helpers but harmless here -----------

    def get_entity(self, kind: str, name: str):
        # Helpers that try this should call register_ref_resolve instead.
        # Returning None preserves any "skip when missing" code paths.
        return None


def _purge_gone_subs(s, record: IngestRecord, rel: str, rows: "list[int]") -> int:
    """Remove the record's PREVIOUS sub-entities (`<rel>::<name>` rows: `rel` is the file's)
    that this version no longer produces; returns the rows removed (bsd-331 B2-1, both
    routes). The purge `rmx sync` ran before 33.1 kept the doc in place removed them; nothing
    else did, so a renamed or removed `### PascalCase` kept its row and its `specifies` edge
    forever (on `rmx ingest` too, before). An unchanged sub-row is in `rows` and untouched."""
    keep = set(rows)
    gone = [int(r[0]) for r in s._connect().execute(
        "SELECT id FROM entities WHERE partition_id = ? AND starts_with(name, ?)",
        (s.partition_id, f"{rel}::")).fetchall()
        if int(r[0]) not in keep]
    for eid in gone:
        s.purge_entity(eid)
    return len(gone)


def clear_record_output(s, record: IngestRecord, doc_eid: int,
                        sub_eids: "list[int]"):
    """The `Store.replacing_links` scope over a markdown semantic record's
    PREVIOUS output on the rows it is about to rewrite (the file-level `doc` row
    and its sub-entities): the record's link writes run inside it, and its exit
    writes only the difference (task 33.1 D3, bug-517); its `cleared` is the
    links removed. Code records (`doc_kind != "doc"`) are left alone (an empty
    scope). Evidence keeps its clear-and-add: the record's evidence goes here.

    Task 31.1 R6 fold 2 (bsd-311r6 c-B2, ruling L330 (2), 2026-11-29): the
    record only adds. Before R6 its rows were purged with the path on every
    ingest; under R6 (bug-353) a lenient doc's row IS the GMD doc row and is
    kept, so an edit of `**Related:** x.md` to `y.md` left both. The record's
    links are found by their evidence, which the record keys by the file's
    relpath (`related-to`, `defines` / `specifies`, `is_a`), plus the
    evidence-less `mentions` it writes onto its sub-entities. Each is kept
    under the pin rule of L330 (1) (`ingest_gmd.kept_other_end_sql`, judged
    on the concept end); the evidence rows of the links it clears go with
    them (`Store.take_file_evidence`), while a kept link keeps its evidence,
    and a link that also carries learned evidence is never the record's to
    clear (ruling L333 (1)). The record then writes this version's."""
    if record.doc_kind != "doc":
        return s.replacing_links(())
    from refmatrix.ingest_gmd import kept_other_end_sql
    rows = sorted({int(doc_eid), *(int(i) for i in sub_eids if i is not None)})
    con = s._connect()
    marks = ", ".join("?" for _ in rows)
    # The record's evidence-keyed links on these rows, and the evidence-less
    # `mentions` it writes onto its sub-entities; a learned row's key is never
    # the record's (L333 (1)).
    ev_file = record.evidence_file or record.rel
    _purge_gone_subs(s, record, ev_file, rows)
    ev_keys = {(r[0], int(r[1]), int(r[2])) for r in con.execute(
        f"SELECT lt.name, ev.concept_id, ev.entity_id FROM linkage_evidence ev "
        f"JOIN linkage_types lt ON lt.id = ev.linkage_id "
        f"WHERE ev.file = ? AND ev.entity_id IN ({marks}) "
        f"AND COALESCE(ev.detail, '') NOT LIKE 'rel: %' "
        f"AND COALESCE(ev.detail, '') NOT LIKE 'learned from grep%'",
        (ev_file, *rows)).fetchall()}
    learned = {(r[0], int(r[1]), int(r[2])) for r in con.execute(
        f"SELECT lt.name, ev.concept_id, ev.entity_id FROM linkage_evidence ev "
        f"JOIN linkage_types lt ON lt.id = ev.linkage_id "
        f"WHERE ev.entity_id IN ({marks}) "
        f"AND COALESCE(ev.detail, '') LIKE 'learned from grep%'", rows).fetchall()}
    keys = set(ev_keys)
    subs = [i for i in rows if i != int(doc_eid)]
    if subs:
        sm = ", ".join("?" for _ in subs)
        keys.update((r[0], int(r[1]), int(r[2])) for r in con.execute(
            f"SELECT lt.name, el.concept_id, el.entity_id FROM entity_links el "
            f"JOIN linkage_types lt ON lt.id = el.linkage_id "
            f"WHERE el.entity_id IN ({sm}) AND lt.name = 'mentions'", subs).fetchall())
    if not keys:
        return s.replacing_links(())
    concept_ids = sorted({c for _l, c, _e in keys})
    cm = ", ".join("?" for _ in concept_ids)
    kept = {int(r[0]) for r in con.execute(
        f"SELECT c.id FROM entities c WHERE c.id IN ({cm}) "
        f"AND {kept_other_end_sql('c', len(rows))}", (*concept_ids, *rows)).fetchall()}
    # The evidence of a kept link stays with it (L333 (1)); the rest goes.
    s.take_file_evidence(ev_file, rows, keep_concepts=kept)
    return s.replacing_links([k for k in keys if k[1] not in kept and k not in learned])


def apply_record(
    s,
    record: IngestRecord,
    *,
    adr_num_to_eid: dict[str, int] | None = None,
) -> int:
    """Materialize a record against the real Store. Single-threaded,
    runs under the caller's transaction. Returns the number of ops
    applied (entities created + links + evidence rows)."""
    adr_num_to_eid = adr_num_to_eid or {}
    n = 0

    # 1. doc-level entity
    doc_eid = s.upsert_entity(
        kind=record.doc_kind, name=record.rel,
        path=record.file_path, tldr=record.doc_tldr, meta=record.doc_meta,
    )
    n += 1
    if record.mtime is not None:
        try:
            s.mark_tracked(record.file_path, record.mtime)
        except OSError:
            pass

    # 2. sub entities (need real ids before link replay)
    sub_ids: dict[tuple[str, str], int] = {}
    for sub in record.sub_entities:
        sub_ids[(sub["kind"], sub["qname"])] = s.upsert_entity(
            kind=sub["kind"], name=sub["qname"],
            path=record.file_path, tldr=sub.get("tldr"), meta=sub.get("meta"),
        )
        n += 1

    # 2b. the record's previous output on these rows is replaced (L330 (2); task 33.1 D3:
    # the scope opens around step 6's link writes and writes only the difference)
    replacing = clear_record_output(s, record, doc_eid, list(sub_ids.values()))

    # 3. concepts
    concept_ids: dict[str, int] = {}
    for c in record.concepts:
        concept_ids[c["name"]] = s.add_concept(
            c["name"], description=c.get("description"),
        )

    # 4. namespaced concepts
    ns_concept_ids: dict[tuple[str, str], int] = {}
    for c in record.ns_concepts:
        ns_concept_ids[(c["ns"], c["name"])] = s.add_namespaced_concept(
            c["ns"], c["name"], description=c.get("description"),
        )

    # 5. path-based ref resolutions — real store available here
    ref_ids: dict[str, int | None] = {}
    for r in record.ref_resolves:
        found: int | None = None
        for cand in r["candidates"]:
            ent = s.get_entity(cand[0], cand[1])
            if ent is not None:
                found = ent.id
                break
        ref_ids[r["key"]] = found

    def _resolve(ref: str) -> int | None:
        if ref == "@doc":
            return doc_eid
        if ref.startswith("@sub:"):
            kind, _, qname = ref[len("@sub:"):].partition("/")
            return sub_ids.get((kind, qname))
        if ref.startswith("@concept:"):
            return concept_ids.get(ref[len("@concept:"):])
        if ref.startswith("@nsconcept:"):
            ns, _, name = ref[len("@nsconcept:"):].partition("/")
            return ns_concept_ids.get((ns, name))
        if ref.startswith("@adr:"):
            return adr_num_to_eid.get(ref[len("@adr:"):])
        if ref.startswith("@ref:"):
            return ref_ids.get(ref[len("@ref:"):])
        return None

    # 6. linkage ops, batched
    # Verbs first: `get_linkage_id` raises on an unknown type, so a link op
    # using a verb this store has never seen must not reach the flush before
    # the type exists.
    for op in record.ops:
        if op["op"] == "add_linkage_type":
            s.add_linkage_type(
                op["linkage"], directed=op.get("directed", True),
                description=op.get("description"),
            )
    with replacing, s.deferred_links():
        for op in record.ops:
            if op["op"] == "add_linkage_type":
                continue
            src = _resolve(op["c"])
            dst = _resolve(op["e"])
            if src is None or dst is None:
                continue
            kind = op["op"]
            if kind == "link":
                s.link(op["linkage"], src, dst, weight=op.get("weight"))
            elif kind == "weighted_link":
                s.weighted_link(
                    op["linkage"], src, dst, weight=op["weight"],
                )
            elif kind == "evidence":
                s.add_evidence(
                    op["linkage"], src, dst,
                    file=op.get("file"), line=op.get("line"),
                    span_end=op.get("span_end"), detail=op.get("detail"),
                )
            n += 1
    return n


def bulk_apply_records(
    s,
    records: "list[IngestRecord]",
    *,
    adr_num_to_eid: dict[str, int] | None = None,
) -> int:
    """Bulk equivalent of calling `apply_record` for each record in turn.

    Collects the doc + sub entities and the bare/namespaced concepts across
    ALL records and creates them in batched statements (`bulk_upsert_entity` +
    `_bulk_add_concepts`) -- one table scan per group instead of ~1 upsert per
    item, which is the cost that dominated `rmx ingest` on a large tree
    (per-record `apply_record` over thousands of markdown files). Links are
    then replayed per record inside one `deferred_links()` flush, exactly as
    `apply_record` does.

    Produces the same graph as a per-record apply: entity de-dup is by
    (kind, name) just like upsert, concept order/description first-wins is
    preserved by collection order, and the link conflict semantics are
    unchanged (same `s.link` / `s.weighted_link` calls, one buffered flush)."""
    from refmatrix.ingest import _bulk_add_concepts  # lazy: avoid import cycle
    adr_num_to_eid = adr_num_to_eid or {}
    records = [r for r in records if r is not None]
    if not records:
        return 0

    # ---- collect unique entities + concepts across all records ----
    doc_rows: list = []                         # one per record, in order
    sub_seen: dict[tuple[str, str], tuple] = {}  # (kind,qname) -> (path, meta, tldr)
    sub_order: list[tuple[str, str]] = []
    concept_specs: list[tuple[str, str | None]] = []      # (name, desc)
    ns_specs: list[tuple[str, str | None]] = []           # ("ns/name", desc)
    for rec in records:
        doc_rows.append(
            (rec.doc_kind, rec.rel, rec.file_path, rec.doc_tldr, rec.doc_meta)
        )
        for sub in rec.sub_entities:
            key = (sub["kind"], sub["qname"])
            if key not in sub_seen:
                sub_seen[key] = (rec.file_path, sub.get("meta"),
                                 sub.get("tldr"))
                sub_order.append(key)
        for c in rec.concepts:
            concept_specs.append((c["name"], c.get("description")))
        for c in rec.ns_concepts:
            ns_specs.append((f'{c["ns"]}/{c["name"]}', c.get("description")))

    # ---- bulk-create entities + concepts ----
    doc_ids = s.bulk_upsert_entity(doc_rows)
    doc_eid_by_rel: dict[tuple[str, str], int] = {}
    for (k, name, *_rest), eid in zip(doc_rows, doc_ids):
        doc_eid_by_rel[(k, name)] = eid

    sub_rows = [
        (k, q, sub_seen[(k, q)][0], sub_seen[(k, q)][2], sub_seen[(k, q)][1])
        for (k, q) in sub_order
    ]
    sub_id_list = s.bulk_upsert_entity(sub_rows)
    sub_eid = {key: eid for key, eid in zip(sub_order, sub_id_list)}

    for rec in records:
        if rec.mtime is not None:
            try:
                s.mark_tracked(rec.file_path, rec.mtime)
            except OSError:
                pass

    concept_ids = _bulk_add_concepts(s, concept_specs)
    ns_concept_ids = _bulk_add_concepts(s, ns_specs)

    n = len(doc_rows) + len(sub_order)

    # Verbs first, across ALL records: `get_linkage_id` raises on an unknown
    # type, so a link op using a verb this store has never seen must not reach
    # the flush before the type exists.
    for rec in records:
        for op in rec.ops:
            if op["op"] == "add_linkage_type":
                s.add_linkage_type(
                    op["linkage"], directed=op.get("directed", True),
                    description=op.get("description"),
                )

    # ---- per-record ref resolution + link replay (one batched flush) ----
    with s.deferred_links():
        for rec in records:
            doc_eid = doc_eid_by_rel[(rec.doc_kind, rec.rel)]
            # the record's previous output on its rows is replaced (L330 (2)); the scope
            # judges this record's link writes at the call, inside the outer buffer, and
            # writes only the difference at its exit (task 33.1 D3)
            with clear_record_output(s, rec, doc_eid, [
                sub_eid.get((sub["kind"], sub["qname"])) for sub in rec.sub_entities]):
                ref_ids: dict[str, int | None] = {}
                for r in rec.ref_resolves:
                    found: int | None = None
                    for cand in r["candidates"]:
                        ent = s.get_entity(cand[0], cand[1])
                        if ent is not None:
                            found = ent.id
                            break
                    ref_ids[r["key"]] = found

                def _resolve(ref: str) -> int | None:
                    if ref == "@doc":
                        return doc_eid
                    if ref.startswith("@sub:"):
                        kind, _, qname = ref[len("@sub:"):].partition("/")
                        return sub_eid.get((kind, qname))
                    if ref.startswith("@concept:"):
                        return concept_ids.get(ref[len("@concept:"):])
                    if ref.startswith("@nsconcept:"):
                        ns, _, name = ref[len("@nsconcept:"):].partition("/")
                        return ns_concept_ids.get(f"{ns}/{name}")
                    if ref.startswith("@adr:"):
                        return adr_num_to_eid.get(ref[len("@adr:"):])
                    if ref.startswith("@ref:"):
                        return ref_ids.get(ref[len("@ref:"):])
                    return None

                for op in rec.ops:
                    if op["op"] == "add_linkage_type":
                        continue
                    src = _resolve(op["c"])
                    dst = _resolve(op["e"])
                    if src is None or dst is None:
                        continue
                    kind = op["op"]
                    if kind == "link":
                        s.link(op["linkage"], src, dst, weight=op.get("weight"))
                    elif kind == "weighted_link":
                        s.weighted_link(
                            op["linkage"], src, dst, weight=op["weight"],
                        )
                    elif kind == "evidence":
                        s.add_evidence(
                            op["linkage"], src, dst,
                            file=op.get("file"), line=op.get("line"),
                            span_end=op.get("span_end"), detail=op.get("detail"),
                        )
                    n += 1
    return n
