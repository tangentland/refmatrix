"""
`rmx primer` — emit a density-ranked, symbol-shape-filtered map of the
top-N concepts, written to `.refmatrix/PRIMER.md` by the SessionStart
hook's background regen and printed into a session by its own SessionStart
entry (the `primer_context` hook flag). bug-740 (2026-12-09): it used to be
`@`-imported from a project's CLAUDE.md, which Claude Code reads at load,
before the regen rewrites the file, so every startup sent it twice.

Two forms (L625, 2026-12-09; its A1: the relational form is form S, L479):

- `relational` (the default): form S, labeled sparse rows
  (relational-context-form-2026-12 #recommendation), the form task 24.6 R10
  ships for injected context. A `# legend` of the codes the rows use, then
  one row per symbol in rank order: `#<rank> <symbol> [@<path>[:<line>]]
  <code>:<count> ... n=<cells>`, a cell per relation the symbol has, its
  count of entities, read from the symbol as the anchor through
  `context.relation_code` (bug-549's one direction table: `cr` its callers,
  `ce` its callees), and its legend states each direction. The counts form
  reads direction through the same table (since bug-549, 2026-12-05); the
  backwards primer in relational-context-form-2026-12 #d1 predates that fix.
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

from refmatrix.context import _row_id, direction_from_anchor, relation_code, relational_legend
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
    """The primer text. `form` (L625 A1): `relational` (form S, labeled sparse rows, the
    default) or `counts` (one `name(total) linkage:N ...` line per concept, the output before
    L625). Both select the same symbols in the same order under the same `max_tokens` budget."""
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
         "#   orientation (one row per symbol, its cells in the legend) — then query:"),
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
        header.insert(2, "# form: relational (S) — `#<rank> <symbol> [@<path>[:<line>]] "
                         "<code>:<count> ... n=<cells>`, each count the entities in that "
                         "relation, read from the row's symbol (the anchor); `--form counts` "
                         "for NAME(total) linkage:count")
        return _relational_body(s, selected, header, max_tokens=max_tokens)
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



# The cell order of a row: the relations as `context.RELATION_CODES` lists them, read from the
# symbol (`direction_from_anchor`), then any other linkage by name.
_CELL_ORDER = ("defines", "implements", "called_by", "calls", "imports", "mentions", "is_a",
               "related-to")


def relational_row(rank: int, name: str, by_link: "dict[str, int]", where: "str | None",
                   codes: "dict[str, str]") -> str:
    """One symbol's form S row (L625 A1): `#<rank> <id> [@<where>] <code>:<count> ...
    n=<cells>`. `by_link` is the symbol's stored linkage counts; each is read from the symbol as
    the anchor (`context.relation_code`, bug-549's table), so a stored `calls` count (the
    entities that call it) lands on `cr` and a stored `called_by` count on `ce`. The codes the
    row uses are added to `codes` (code -> legend text)."""
    cells: "dict[str, list]" = {}               # code -> [read relation, count, legend text]
    for ln, n in by_link.items():
        code, text = relation_code("concept", ln)
        cell = cells.setdefault(code, [direction_from_anchor("concept", ln), 0, text])
        cell[1] += n

    def order(code: str) -> tuple:
        read = cells[code][0]
        return (_CELL_ORDER.index(read) if read in _CELL_ORDER else len(_CELL_ORDER), code)
    ordered = sorted(cells, key=order)
    for c in ordered:
        codes.setdefault(c, cells[c][2])
    shown = [f"{c}:{cells[c][1]}" for c in ordered]
    at = f" @{_row_id(where)}" if where else ""
    return f"#{rank} {_row_id(name)}{at}" + "".join(f" {c}" for c in shown) + f" n={len(shown)}"


def _definition_sites(s: Store, selected: list[dict]) -> "dict[int, str]":
    """{concept id: `<path>:<line>` or `<path>`} of each selected symbol's definition, when it
    has one: the first `linkage_evidence` line of a `defines` row; else a defining entity's
    own `file`/`line` (its metadata) or path, relative to the project when inside it. One query
    over the selection."""
    import json
    if not selected:
        return {}
    cids = [r["concept_id"] for r in selected]
    ph = ",".join("?" * len(cids))
    rows = s._connect().execute(
        f"""
        SELECT el.concept_id AS cid, e.name AS ename, e.path AS path, e.meta AS meta,
               ev.file AS efile, ev.line AS eline
        FROM entity_links el
        JOIN linkage_types lt ON lt.id = el.linkage_id AND lt.name = 'defines'
        JOIN entities e ON e.id = el.entity_id
        LEFT JOIN (
            SELECT entity_id, concept_id, arg_min(file, line) AS file, MIN(line) AS line
            FROM linkage_evidence
            WHERE line IS NOT NULL AND concept_id IN ({ph})
              AND linkage_id = (SELECT id FROM linkage_types WHERE name = 'defines')
            GROUP BY entity_id, concept_id
        ) ev ON ev.entity_id = el.entity_id AND ev.concept_id = el.concept_id
        WHERE el.concept_id IN ({ph})
        ORDER BY el.concept_id, e.name
        """,
        [*cids, *cids],
    ).fetchall()
    proj = getattr(s, "root", None)
    proj = proj.parent if proj is not None else None

    def rel(p: "str | None") -> "str | None":
        if not p:
            return None
        if proj is not None:
            try:
                from pathlib import Path
                return Path(p).relative_to(proj).as_posix()
            except ValueError:
                return p
        return p

    best: "dict[int, tuple[int, str]]" = {}        # cid -> (rank of the kind of site, site)
    for r in rows:
        try:
            meta = json.loads(r["meta"]) if r["meta"] else {}
        except ValueError:
            meta = {}
        meta = meta if isinstance(meta, dict) else {}
        if r["efile"] and r["eline"] is not None:
            cand = (0, f"{r['efile']}:{r['eline']}")
        elif isinstance(meta.get("line"), int):
            cand = (1, f"{meta.get('file') or rel(r['path']) or r['ename']}:{meta['line']}")
        elif meta.get("file") or r["path"]:
            cand = (2, str(meta.get("file") or rel(r["path"])))
        else:
            continue
        have = best.get(r["cid"])
        if have is None or cand[0] < have[0]:
            best[r["cid"]] = cand
    return {cid: site for cid, (_k, site) in best.items()}


def _relational_body(s: Store, selected: list[dict], header: list[str], *,
                     max_tokens: int) -> str:
    """Form S under the `max_tokens` budget (L625 A1): the legend of the codes the shown rows
    use, then the rows in rank order. A row enters whole, with any legend line it adds, or not;
    the budget stops at the first row that does not fit, and the closing lines say how many
    were shown."""
    sites = _definition_sites(s, selected)
    used = sum(len(line) // 4 for line in header) + len(header)
    used += len("# legend") // 4 + 1
    codes: "dict[str, str]" = {}
    rows: list[str] = []
    truncated = False
    for rank, r in enumerate(selected, 1):
        new_codes = dict(codes)
        row = relational_row(rank, r["name"], r["by_link"], sites.get(r["concept_id"]),
                             new_codes)
        added = [f"{c} = {t}" for c, t in new_codes.items() if c not in codes]
        cost = len(row) // 4 + 1 + sum(len(a) // 4 + 1 for a in added)
        if used + cost > max_tokens:
            truncated = True
            break
        rows.append(row)
        codes = new_codes
        used += cost
    out_lines = list(header) + relational_legend(codes).splitlines() + rows
    if truncated:
        out_lines.append(f"# [truncated by --max-tokens={max_tokens}; "
                         f"showed {len(rows)} of {len(selected)} symbols]")
    out_lines.append("")
    out_lines.append(f"# {len(rows)} of {len(selected)} symbols shown, ~{used} tokens")
    return "\n".join(out_lines)
