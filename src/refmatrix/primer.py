"""
`rmx primer` — emit a density-ranked, symbol-shape-filtered map of the
top-N concepts, written to `.refmatrix/PRIMER.md` by the SessionStart
hook's background regen and printed into a session by its own SessionStart
entry (the `primer_context` hook flag). bug-740 (2026-12-09): it used to be
`@`-imported from a project's CLAUDE.md, which Claude Code reads at load,
before the regen rewrites the file, so every startup sent it twice.

Two forms (L625, 2026-12-09):

- `relational` (the default): one typed edge per line, `<subject> <verb>
  <object>`, each true read left to right (the form meas-struct rendered,
  plan36-structure-2026-12-08 #prereg-arms). Per symbol, in rank order: its
  definitions (`<entity> defines <symbol> <path>:<line>`, at most 2), then at
  most one edge per linkage in the order calls, called_by, imports, mentions,
  each naming the linked entity with the most links of its own.
- `counts`: one line per concept, `concept_name(total_refs) defines:N
  called_by:N mentions:N ...` (the form before L625, unchanged).

Filtering heuristics (both forms):
- "symbol-like" names: contain _ or . or :: or a lowercase-then-uppercase
  transition (camelCase). This is what separates `register_graph_object`
  from `data` or `value`.
- exclude noise namespaces (keyword/ by default).
- token budget — stop when the running estimate hits --max-tokens.
"""
from __future__ import annotations

import re
import time

from refmatrix.context import direction_from_anchor
from refmatrix.store import Store


# Identifier-shaped name detector. We accept either:
# - any namespaced concept (the slash itself is signal that it's structured)
# - or one of: underscore, dot, "::", lower→upper transition (camelCase)
# This treats `import/json` as symbol-like even though the bare token is short.
_SYMBOL_RE = re.compile(r"_|\.|::|[a-z][A-Z]")


def is_symbol_like(name: str) -> bool:
    if "/" in name:
        return True
    return bool(_SYMBOL_RE.search(name))


def concept_density(
    s: Store,
    kinds: tuple[str, ...] = ("concept",),
    include_noise: bool = False,
    partition_scoped: bool = True,
) -> list[dict]:
    """Aggregate (concept, total_refs, per-linkage counts) sorted by total desc.

    `partition_scoped` (default on) restricts to the store's active partition —
    without it, the same concept name in multiple partitions returns separate
    rows and the ranked list shows duplicates."""
    placeholders = ",".join("?" * len(kinds))
    noise_clause = "" if include_noise else " AND c.noise = 0"
    params: list = list(kinds)
    part_clause = ""
    if partition_scoped and s._partition_id is not None:
        part_clause = " AND c.partition_id = ?"
        params.append(s._partition_id)
    rows = s._connect().execute(
        f"""
        SELECT el.concept_id   AS cid,
               c.name           AS name,
               lt.name           AS linkage,
               COUNT(*)          AS n
        FROM entity_links el
        JOIN linkage_types lt ON lt.id = el.linkage_id
        JOIN entities c       ON c.id = el.concept_id
        WHERE c.kind IN ({placeholders}){noise_clause}{part_clause}
        GROUP BY el.concept_id, c.name, lt.name
        """,
        params,
    ).fetchall()

    by_cid: dict[int, dict] = {}
    for r in rows:
        d = by_cid.setdefault(r["cid"], {
            "concept_id": r["cid"], "name": r["name"],
            "by_link": {}, "total": 0,
        })
        d["by_link"][r["linkage"]] = r["n"]
        d["total"] += r["n"]
    out = sorted(by_cid.values(), key=lambda d: (-d["total"], d["name"]))
    return out


PRIMER_FORMS = ("relational", "counts")

# The relational form's edge order per symbol (L625): definitions first, then one edge per
# linkage as it reads from the symbol (`direction_from_anchor`), in this order.
RELATIONAL_DEFINES_MAX = 2
RELATIONAL_LINKAGES = ("calls", "called_by", "imports", "mentions")


def build_primer(
    s: Store,
    *,
    top_n: int = 150,
    symbol_like_only: bool = True,
    exclude_namespaces: tuple[str, ...] = ("keyword",),
    min_refs: int = 2,
    max_tokens: int = 2000,
    include_noise: bool = False,
    form: str = "relational",
) -> str:
    """The primer text. `form` (L625): `relational` (one typed edge per line, the default) or
    `counts` (one `name(total) linkage:N ...` line per concept, the output before L625). Both
    select the same symbols in the same order under the same `max_tokens` budget."""
    if form not in PRIMER_FORMS:
        raise ValueError(f"primer form {form!r}: one of {', '.join(PRIMER_FORMS)}")
    rows = concept_density(s, include_noise=include_noise)
    excluded = set(exclude_namespaces)

    selected: list[dict] = []
    for r in rows:
        name = r["name"]
        if r["total"] < min_refs:
            break  # rows are sorted desc; once below threshold, all remaining are too
        if "/" in name:
            ns = name.split("/", 1)[0]
            if ns in excluded:
                continue
        if symbol_like_only and not is_symbol_like(name):
            continue
        selected.append(r)
        if len(selected) >= top_n:
            break

    header = [
        "# refmatrix primer — top reference-dense symbols",
        f"# generated {time.strftime('%Y-%m-%d %H:%M')} | "
        f"top_n={top_n} symbol_like={symbol_like_only} "
        f"exclude={','.join(sorted(excluded))} min_refs={min_refs}",
        "#",
        "# WHY THIS over raw grep + Read: ONE query returns RANKED, "
        "token-compressed",
        "#   hits with `path:line` provenance — the graph's structure when it "
        "has it,",
        "#   a literal grep floor when it doesn't. It degrades to grep, NEVER "
        "to nothing.",
        "#   Make `rmx context` your FIRST lookup, not your last. The list "
        "below is just",
        ("#   orientation (NAME(total_refs) linkage:count …) — then query:"
         if form == "counts" else
         "#   orientation (one typed edge per line, read below) — then query:"),
        "#",
        "#   rmx context \"<what you're looking for>\"   # THE first stop. Plain "
        "english",
        "#       OR a symbol: BM25-ranked code/doc hits + graph neighbors, each "
        "with a",
        "#       `path:line` + snippet. Unknown phrase still greps; never empty "
        "when the",
        "#       terms exist on disk. Daemon up → learns the hit (protected) so "
        "next is",
        "#       indexed. (`--no-grep` to skip the floor.)",
        "#   rmx context <name> --expand N             # ±N source lines per "
        "code hit (grep -C)",
        "#   rmx context <name> --hit-lines nums|text  # WHERE a concept is "
        "used per",
        "#       neighbor: nums = all hit line numbers (`file:12,40,77`); text "
        "= each",
        "#       line WITH its source (grep -n). first (default) = one "
        "`file:line`.",
        "#   rmx neighbors <name>     # graph walk        "
        "rmx query \"<dsl>\"   # set algebra",
        "#   curate: rmx protect|unprotect|noise|unnoise|forget <sel>   "
        "(sel = NAME /",
        "#       --like GLOB / --namespace NS / --kind K) — pin keepers, forget "
        "cruft.",
        "",
    ]
    if form == "relational":
        header.insert(2, "# form: relational — one typed edge per line, `<subject> <verb> "
                         "<object>`, true read left to right (`--form counts` for the counts)")
        return _relational_body(s, selected, header, max_tokens=max_tokens,
                                include_noise=include_noise)
    out_lines = list(header)
    used = sum(len(line) // 4 for line in header) + len(header)

    for r in selected:
        # bug-549: a primer line is a concept's, so its `calls` count is its callers and its
        # `called_by` count its callees; the shared direction table names each as it reads.
        read: dict[str, int] = {}
        for ln, n in r["by_link"].items():
            k = direction_from_anchor("concept", ln)
            read[k] = read.get(k, 0) + n
        link_str = " ".join(f"{ln}:{n}" for ln, n in sorted(read.items()))
        line = f"{r['name']}({r['total']}) {link_str}"
        cost = len(line) // 4 + 1
        if used + cost > max_tokens:
            out_lines.append(
                f"# [truncated by --max-tokens={max_tokens}; "
                f"showed {len(out_lines) - len(header)} of {len(selected)} candidates]"
            )
            break
        out_lines.append(line)
        used += cost

    out_lines.append("")
    out_lines.append(f"# {len(selected)} candidates, ~{used} tokens")
    return "\n".join(out_lines)


def _symbol_edges(s: Store, selected: list[dict], *, include_noise: bool
                  ) -> "dict[int, dict[str, list[tuple]]]":
    """{concept id: {stored linkage: [(entity name, refs, file, line), ...]}} for the selected
    concepts: per (concept, linkage) the linked entities with the most links of their own
    (`entity_links` rows the entity takes part in), most first, ties by name; `defines` keeps
    RELATIONAL_DEFINES_MAX with the first `linkage_evidence` line of each, every other linkage
    one. One query over the selection, not one per symbol."""
    if not selected:
        return {}
    cids = [r["concept_id"] for r in selected]
    wanted = ("defines", "calls", "called_by", "imports", "mentions")
    ph = ",".join("?" * len(cids))
    lph = ",".join("?" * len(wanted))
    noise = "" if include_noise else " AND e.noise = 0"
    rows = s._connect().execute(
        f"""
        WITH cand AS (
            SELECT el.concept_id AS cid, el.entity_id AS eid, el.linkage_id AS lid,
                   lt.name AS linkage
            FROM entity_links el
            JOIN linkage_types lt ON lt.id = el.linkage_id
            WHERE el.concept_id IN ({ph}) AND lt.name IN ({lph})
        ),
        own AS (
            SELECT entity_id AS eid, COUNT(*) AS refs
            FROM entity_links
            WHERE entity_id IN (SELECT DISTINCT eid FROM cand)
            GROUP BY entity_id
        ),
        ranked AS (
            SELECT c.cid, c.eid, c.lid, c.linkage, e.name AS ename, o.refs,
                   ROW_NUMBER() OVER (PARTITION BY c.cid, c.linkage
                                      ORDER BY o.refs DESC, e.name) AS rk
            FROM cand c
            JOIN entities e ON e.id = c.eid
            JOIN own o ON o.eid = c.eid
            WHERE TRUE{noise}
        )
        SELECT r.cid, r.linkage, r.ename, r.refs, ev.file, ev.line
        FROM ranked r
        LEFT JOIN (
            SELECT entity_id, linkage_id, concept_id,
                   arg_min(file, COALESCE(line, 0)) AS file, MIN(line) AS line
            FROM linkage_evidence
            WHERE concept_id IN ({ph})
            GROUP BY entity_id, linkage_id, concept_id
        ) ev ON ev.entity_id = r.eid AND ev.linkage_id = r.lid AND ev.concept_id = r.cid
        WHERE r.rk <= CASE WHEN r.linkage = 'defines' THEN {RELATIONAL_DEFINES_MAX} ELSE 1 END
        ORDER BY r.cid, r.linkage, r.rk
        """,
        [*cids, *wanted, *cids],
    ).fetchall()
    out: "dict[int, dict[str, list[tuple]]]" = {}
    for r in rows:
        out.setdefault(r["cid"], {}).setdefault(r["linkage"], []).append(
            (r["ename"], r["refs"], r["file"], r["line"]))
    return out


def relational_lines(name: str, edges: "dict[str, list[tuple]]") -> list[str]:
    """One symbol's typed edges, each true read left to right (L625). Definitions first,
    `<entity> defines <symbol>` with `<file>:<line>` where the evidence has it; then one edge per
    linkage as it READS from the symbol (`direction_from_anchor`, bug-549), in
    RELATIONAL_LINKAGES order. A call is stored `caller --calls--> callee concept` and `callee
    --called_by--> caller concept`, so from the symbol a stored `called_by` row is what it calls
    (`<symbol> calls <entity>`) and a stored `calls` row what calls it (`<symbol> called_by
    <entity>`); `imports` and `mentions` read as stored, the entity first (`<entity> imports
    <symbol>`)."""
    lines: list[str] = []
    for ename, _refs, file, line in edges.get("defines", [])[:RELATIONAL_DEFINES_MAX]:
        where = f" {file}:{line}" if file and line is not None else ""
        lines.append(f"{ename} defines {name}{where}")
    by_read: "dict[str, tuple[str, str]]" = {}
    for stored, hits in edges.items():
        if stored == "defines" or not hits:
            continue
        read = direction_from_anchor("concept", stored)
        by_read[read] = (stored, hits[0][0])
    for read in RELATIONAL_LINKAGES:
        if read not in by_read:
            continue
        stored, ename = by_read[read]
        if read != stored:                   # flipped for a concept anchor: the symbol first
            lines.append(f"{name} {read} {ename}")
        else:                                # as stored: the entity first
            lines.append(f"{ename} {stored} {name}")
    return lines


def _relational_body(s: Store, selected: list[dict], header: list[str], *, max_tokens: int,
                     include_noise: bool) -> str:
    """The relational form's body under the `max_tokens` budget (L625): a symbol enters whole
    or not, the budget stops at the first symbol that does not fit, and the closing lines say how
    many were shown. A symbol none of whose edges is one of the five linkages (an `is_a`-only
    concept like `kind/function`) gets one edge of its largest linkage, as stored."""
    edges = _symbol_edges(s, selected, include_noise=include_noise)
    out_lines = list(header)
    used = sum(len(line) // 4 for line in header) + len(header)
    shown = 0
    truncated = False
    for r in selected:
        lines = relational_lines(r["name"], edges.get(r["concept_id"], {}))
        if not lines:
            top = max(r["by_link"].items(), key=lambda kv: (kv[1], kv[0]))[0]
            lines = [f"{n} {top} {r['name']}" for n in _top_entity(s, r["concept_id"], top,
                                                                   include_noise)]
            if not lines:
                continue
        cost = sum(len(line) // 4 + 1 for line in lines)
        if used + cost > max_tokens:
            truncated = True
            break
        out_lines.extend(lines)
        used += cost
        shown += 1
    if truncated:
        out_lines.append(f"# [truncated by --max-tokens={max_tokens}; "
                         f"showed {shown} of {len(selected)} symbols]")
    out_lines.append("")
    out_lines.append(f"# {shown} of {len(selected)} symbols shown, ~{used} tokens")
    return "\n".join(out_lines)


def _top_entity(s: Store, concept_id: int, linkage: str, include_noise: bool) -> list[str]:
    """The name of the entity linked to `concept_id` under `linkage` with the most links of its
    own (one name, or none)."""
    noise = "" if include_noise else " AND e.noise = 0"
    rows = s._connect().execute(
        f"""
        SELECT e.name AS name,
               (SELECT COUNT(*) FROM entity_links o WHERE o.entity_id = el.entity_id) AS refs
        FROM entity_links el
        JOIN linkage_types lt ON lt.id = el.linkage_id
        JOIN entities e ON e.id = el.entity_id
        WHERE el.concept_id = ? AND lt.name = ?{noise}
        ORDER BY refs DESC, e.name
        LIMIT 1
        """,
        [concept_id, linkage],
    ).fetchall()
    return [r["name"] for r in rows]
