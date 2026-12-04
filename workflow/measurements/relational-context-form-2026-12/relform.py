"""Three renderings of ONE `rmx context` bundle (POP row 1y, L478, perf-relform 2026-12-04).

P = the product's own text renderer (`refmatrix.context.render_text`) run on the bundle the
daemon returned as JSON; `check_p` proves it equals the CLI's text output byte for byte.
S = labeled sparse rows: a legend of purpose-named cell codes, one row per entity naming only
its non-empty cells as `code:value`, a row total, ranked rows first (bundle rank), the rest
(rel: targets that are not rows) listed by id.
G = a dense grid with the same legend: every column on every row, `.` for an empty cell.

S and G carry the bundle's RELATIONAL facts only: each entity's name, kind, path, every
(linkage -> anchor) cell with its evidence line and weight, and the `rel:` edges parsed out of
memory bodies. They drop the prose payload (snippets, tldrs, bodies), which P keeps; the
questions ask only facts all three forms carry.

Run with the dev interpreter and the clone's src on the path:
  PYTHONPATH=<clone>/src <dev>/.venv-eval/bin/python relform.py
"""
from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUNDLES = HERE / "bundles"
OUT = HERE / "renderings"
SUBGRAPHS = ["s1-hub-function", "s2-memory", "s3-bug", "s4-doc-section", "s5-mixed"]

REPO = "/Users/tholley/claude_tools/refmatrix/"
MEMDIR = "/Users/tholley/.claude/projects/-Users-tholley-claude-tools-refmatrix/memory/"
REL_RE = re.compile(r"^rel: (\S+) -> \[\[([^\]]+)\]\]", re.M)

# Purpose-named cell codes for the (linkage -> anchor) cells. Directions are the STORE's
# semantics for a concept anchor, checked on the catalog copy: a `calls` row calls the anchor,
# a `called_by` row is called by it (P's labels `CALLS` / `CALLED BY` read the other way), a
# typed GMD verb row is the anchor's outbound edge.
CODES = {
    "defines": ("def", "defines the anchor (its definition site)"),
    "calls": ("cr", "calls the anchor (a caller)"),
    "called_by": ("ce", "is called by the anchor (a callee)"),
    "mentions": ("men", "mentions the anchor"),
    "lead": ("lead", "mentions the anchor in its lead lines"),
    "denotes": ("den", "is the doc/memory the anchor's name denotes"),
    "same_as": ("same", "is the same concept as the anchor (another spelling)"),
    "walk": ("walk", "reached by the PPR walk beyond one hop (value = walk mass)"),
    "content": ("hit", "content match for the anchor's terms (value = BM25 score)"),
    "amends": ("amd", "the anchor amends this row"),
    "derives-from": ("der", "the anchor derives from this row"),
    "evidence-for": ("evf", "the anchor is evidence for this row"),
    "part-of": ("prt", "the anchor is part of this row"),
    "specified-by": ("spb", "the anchor is specified by this row"),
    "related-to": ("rel", "the anchor is related to this row"),
    "reinforces": ("rnf", "the anchor reinforces this row"),
    "depends-on": ("dep", "the anchor depends on this row"),
    "supersedes": ("sup", "the anchor supersedes this row"),
    "implements": ("imp", "the anchor implements this row"),
}
# Short codes for the edges a row's OWN body declares (row -> target).
BODY_CODES = {"depends-on": ">dep", "related-to": ">rel", "reinforces": ">rnf",
              "supersedes": ">sup", "amends": ">amd", "part-of": ">prt",
              "derives-from": ">der", "implements": ">imp"}


def short(p: str | None) -> str:
    if not p:
        return "-"
    return p.replace(REPO, "").replace(MEMDIR, "~mem/")


def fmt_w(w) -> str:
    return f"{w:g}"


@dataclass
class Row:
    rank: int
    name: str
    kind: str
    path: str | None
    cells: dict = field(default_factory=dict)       # code -> value ("" = present only)
    body_edges: list = field(default_factory=list)  # (verb, target)


@dataclass
class Model:
    sid: str
    ref: str
    anchor_name: str
    anchor_kind: str
    anchor_path: str | None
    anchor_rels: list
    rows: list
    codes: list            # anchor-cell codes present, in first-seen order
    body_codes: list       # body-edge codes present
    alias_a: str | None    # the anchor's own file, when an edge line lives there
    entries: list          # raw (linkage, name, kind) in bundle order, for answers


def load(sid: str) -> dict:
    return json.loads((BUNDLES / f"{sid}.json").read_text())


def model(sid: str) -> Model:
    d = load(sid)
    a = d["anchor"]
    rows: dict = {}
    codes: list = []
    entries = []
    alias_a = None
    # `A:` names ONE file: the evidence file of every edge written outside the row's own file
    # (the anchor's file, where its `rel:` lines are). Two such files would need two aliases.
    away = {e["file"] for es in d["groups"].values() for e in es
            if e.get("file") and e.get("line") is not None and e.get("file") != e.get("path")}
    assert len(away) <= 1, (sid, away)
    rank = 0
    for ln, es in d["groups"].items():
        code = CODES[ln][0]
        if code not in codes:
            codes.append(code)
        for e in es:
            key = (e["name"], e["kind"])
            entries.append((ln, e["name"], e["kind"]))
            if key not in rows:
                rank += 1
                rows[key] = Row(rank, e["name"], e["kind"], e.get("path"))
            r = rows[key]
            val = ""
            if e.get("line") is not None:
                if e.get("file") and e.get("file") != e.get("path"):
                    alias_a = e["file"]
                    val = f"A:{e['line']}"
                else:
                    val = f"L{e['line']}"
            if e.get("weight") is not None:
                val = (val + "/" if val else "") + "w" + fmt_w(e["weight"])
            r.cells[code] = val
            for verb, tgt in REL_RE.findall(e.get("body") or ""):
                if (verb, tgt) not in r.body_edges:
                    r.body_edges.append((verb, tgt))
    body_codes = []
    for r in rows.values():
        for verb, _ in r.body_edges:
            c = BODY_CODES[verb]
            if c not in body_codes:
                body_codes.append(c)
    return Model(sid, d["ref"], a["name"], a["kind"], a.get("path"),
                 REL_RE.findall(a.get("body") or ""), list(rows.values()), codes,
                 body_codes, alias_a, entries)


# ---------------------------------------------------------------- P: the product renderer
def render_p(sid: str) -> str:
    from refmatrix.context import ContextBundle, ContextEntry, render_text
    from refmatrix.store import Entity
    d = load(sid)
    a = d["anchor"]

    def ent(x, i):
        return Entity(id=i, kind=x["kind"], path=x.get("path"),
                      name=x["name"], tldr=x.get("tldr"), meta={})

    b = ContextBundle(ref=d["ref"], degree=d["degree"])
    b.anchor = ent(a, 0)
    b.anchor_body = a.get("body")
    b.warnings = list(d.get("warnings") or [])
    b.truncated = d["truncated"]
    b.estimated_tokens = d["estimated_tokens"]
    b.helix_note = d.get("helix_note")
    b.helix_neighbor_notes = list(d.get("helix_neighbor_notes") or [])
    i = 0
    for ln, es in d["groups"].items():
        out = []
        for e in es:
            i += 1
            ce = ContextEntry(entity=ent(e, i), linkage=e["linkage"], weight=e["weight"],
                              file=e["file"], line=e["line"], body=e["body"],
                              snippet=e["snippet"], lines=e["lines"])
            ce.hit_lines = [tuple(h) for h in e["hit_lines"]] if e["hit_lines"] else None
            out.append(ce)
        b.groups[ln] = out
    return render_text(b)


def check_p(sid: str) -> bool:
    cli = (BUNDLES / f"{sid}.cli.txt").read_text().rstrip("\n")
    return render_p(sid) == cli


# ---------------------------------------------------------------- S: labeled sparse rows
def legend(m: Model) -> list[str]:
    inv = {v[0]: (k, v[1]) for k, v in CODES.items()}
    out = [f"# subgraph of `{m.anchor_name}` [{m.anchor_kind}] (rmx context, one bundle)",
           "# legend: anchor cells (row -> anchor relation)"]
    for c in m.codes:
        ln, desc = inv[c]
        out.append(f"#   {c:<5}= {desc}  [linkage {ln}]")
    if m.body_codes:
        out.append("# legend: body edges (the row's own body declares `rel: verb -> target`)")
        inv_b = {v: k for k, v in BODY_CODES.items()}
        for c in m.body_codes:
            out.append(f"#   {c:<5}= row {inv_b[c]} target")
    out.append("# values: L<n> = line in the row's own file; "
               + (f"A:<n> = line in the anchor's file {short(m.alias_a)}; " if m.alias_a else "")
               + "w<x> = edge weight; bare code = present")
    return out


def render_s(m: Model) -> str:
    out = legend(m)
    out.append("# row: #rank name [kind] @path | non-empty cells | n = non-empty cell count")
    row_names = {r.name for r in m.rows}
    for r in m.rows:
        cells = [f"{c}:{v}" if v else c for c, v in r.cells.items()]
        cells += [f"{BODY_CODES[vb]}:{t}" for vb, t in r.body_edges]
        out.append(f"#{r.rank} {r.name} [{r.kind}] @{short(r.path)} | {' '.join(cells)} "
                   f"| n={len(cells)}")
    rest = sorted({t for r in m.rows for _, t in r.body_edges} - row_names)
    if rest:
        out.append("# not rows (body-edge targets only), by id: " + ", ".join(rest))
    return "\n".join(out)


# ---------------------------------------------------------------- G: dense grid
def render_g(m: Model) -> str:
    out = legend(m)
    cols = m.codes + m.body_codes
    out.append("# grid: every column on every row; `.` = empty")
    out.append("| # | name | kind | path | " + " | ".join(cols) + " |")
    out.append("|---|---|---|---|" + "---|" * len(cols))
    for r in m.rows:
        vals = []
        for c in m.codes:
            v = r.cells.get(c)
            vals.append("." if v is None else (v or "x"))
        for c in m.body_codes:
            ts = [t for vb, t in r.body_edges if BODY_CODES[vb] == c]
            vals.append(",".join(ts) if ts else ".")
        out.append(f"| {r.rank} | {r.name} | {r.kind} | {short(r.path)} | "
                   + " | ".join(vals) + " |")
    return "\n".join(out)


def main() -> int:
    OUT.mkdir(exist_ok=True)
    ok = True
    for sid in SUBGRAPHS:
        m = model(sid)
        p = render_p(sid)
        same = check_p(sid)
        ok &= same
        (OUT / f"{sid}.P.txt").write_text(p + "\n")
        (OUT / f"{sid}.S.txt").write_text(render_s(m) + "\n")
        (OUT / f"{sid}.G.txt").write_text(render_g(m) + "\n")
        print(f"{sid}: rows={len(m.rows)} P==cli:{same}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
