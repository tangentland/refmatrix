"""
`rmx primer` — emit a density-ranked, symbol-shape-filtered map of the
top-N concepts. Designed to be `@`-included from a project's CLAUDE.md so
any agent has cheap orientation without paying for the whole index.

Output is one line per concept:
    concept_name(total_refs) defines:N called_by:N mentions:N ...

Filtering heuristics:
- "symbol-like" names: contain _ or . or :: or a lowercase-then-uppercase
  transition (camelCase). This is what separates `register_graph_object`
  from `data` or `value`.
- exclude noise namespaces (keyword/, import/) by default.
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


def build_primer(
    s: Store,
    *,
    top_n: int = 150,
    symbol_like_only: bool = True,
    exclude_namespaces: tuple[str, ...] = ("keyword",),
    min_refs: int = 2,
    max_tokens: int = 2000,
    include_noise: bool = False,
) -> str:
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
        "#   orientation (NAME(total_refs) linkage:count …) — then query:",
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
