#!/usr/bin/env python3
"""Move the bookkeeping tables into record files once, and leave each table as a GMD 0.2 view.

Task 35.3 D5 (plan-35, L546; spec `workflow/plans/plan-35-lean-bookkeeping-tasks/
task-35.3-records-and-views.md` `#d5-migration`). One use: the POP's queue, plans and standalone
tables, `releases.md`'s two release tables and the ch-bsd ledger's `OPEN.md` and `CLOSED.md`
become one record file per row (D1) and the tables become views (D2) over them, so a row edit is
one `gmd attr set` on a ~1 KB record instead of an exact-string edit of a 46 KB doc. It stays in
the tree so a consumer (H1.f) can run it on its own POP, and so the lead can re-run it on
`master` at the merge (`#d5-timing`: rows edited while GREEN built are migrated as they stand).

    python3 scripts/records-migrate.py [--root DIR] [--dry-run]

It builds every record and the four view docs in a scratch copy, renders each view with the
vendored renderer (`tools/gmd/lint.py`, loaded by path) and compares the view's rows with the
table it replaces, in order, as cell tuples (GFM's reading: an unescaped `|` splits a cell, even
inside inline code, and `\\|` is a `|`). The only difference allowed is D1's link rewrite
(`[[#x]]` -> `[[<doc id>#x]]`); the findings views are in date order, so a row out of date order
moves, printed as `moved: <id>`. A duplicate id, two ids equal once lowercased, a row whose cell
count differs from its header, a derived anchor lint would refuse, a section that holds neither
its table nor its view, or any other difference: exit 1 naming the table and the row, nothing
written. Equal: the records and the four docs are written (in each doc only the table, now a
view, and the `gmd:` line change) and each table prints `<table>: N rows -> N records`. A table
whose section already holds its view prints `<table>: already a view`, so a second run is a
no-op. Exit 0 migrated or dry run, 1 refused, 2 an invocation error or a missing input.
"""
from __future__ import annotations

import argparse
import importlib.util
import posixpath
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

# The four view docs, under the checkout root.
POP = "workflow/plan-of-plans.md"
RELEASES = "workflow/releases.md"
OPEN = "workflow/bullshit/OPEN.md"
CLOSED = "workflow/bullshit/CLOSED.md"
DOCS = (POP, RELEASES, OPEN, CLOSED)


@dataclass
class Table:
    """One table of D1's map: where it is, where its records go, and its view's parameters."""
    name: str            # the label printed per table
    doc: str             # the doc that holds it, under the checkout root
    section: str         # the anchor of the heading that owns it (`root`: the H1)
    rdir: str            # the records directory under workflow/ (also the ids' namespace)
    id_col: str          # the row-id column's header cell
    id_kind: str         # anchor | title | task | release (D1 `#d1-row-id`)
    node_type: str
    where: str = ""
    sort: str = "order,@anchor"
    date: str = ""       # the findings views sort by this column first
    plan_title: bool = False
    rows: list = field(default_factory=list)


TABLES = [
    Table("plan-of-plans.md#queue", POP, "queue", "pop/queue", "#", "anchor", "pop-row"),
    Table("plan-of-plans.md#plans", POP, "plans", "pop/plans", "#", "anchor", "pop-row",
          plan_title=True),
    Table("plan-of-plans.md#standalone", POP, "standalone", "pop/standalone", "task", "task",
          "pop-row"),
    Table("releases.md#queue-releases", RELEASES, "queue-releases", "pop/releases", "release",
          "release", "release", where="state"),
    Table("releases.md#proposed-1-0", RELEASES, "proposed-1-0", "pop/releases", "release",
          "release", "release", where="theme;!state"),
    Table("OPEN.md#root", OPEN, "root", "bullshit/findings", "id", "title", "bsd-finding",
          where="!outcome", sort="opened,order,@anchor", date="opened"),
    Table("CLOSED.md#root", CLOSED, "root", "bullshit/findings", "id", "title", "bsd-finding",
          where="outcome", sort="closed,order,@anchor", date="closed"),
]
TITLE_PREFIX = {"pop/queue": "POP row", "pop/plans": "POP plan row",
                "pop/standalone": "POP standalone task", "pop/releases": "Release",
                "bullshit/findings": "ch-bsd finding"}
# 35.0 D2 reserves `level` (the store's heading level): the findings' `level` is `severity`
# (L574); the views keep the label `level` through `head=`.
RENAMED = {"level": "severity"}
ANCHOR_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
KEY_RE = re.compile(r"^[a-z][a-z0-9_-]*$")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
HEADING_ANCHOR_RE = re.compile(r"\{#([a-z0-9][a-z0-9._/-]*)[^}]*\}\s*$")
VIEW_RE = re.compile(r"^<!--\s*gmd:view(?:\s+.*?)?\s*-->\s*$")
SEP_CELL_RE = re.compile(r"^:?-{1,}:?$")
FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")


class Refused(Exception):
    """A lossy table: exit 1, nothing written."""


class Missing(Exception):
    """A missing input: exit 2."""


def load_lint(root: Path):
    path = root / "tools" / "gmd" / "lint.py"
    if not path.is_file():
        raise Missing(f"the vendored linter is not at {path}")
    name = "_records_migrate_lint"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def gfm_cells(line: str) -> "list[str]":
    """A table row's cells as GFM reads them, raw: an unescaped `|` splits a cell (inside inline
    code too); `\\|` stays as written (`unescape` turns it into `|`)."""
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [c.strip() for c in re.split(r"(?<!\\)\|", s)]


def unescape(cell: str) -> str:
    return cell.replace("\\|", "|")


def is_separator(line: str) -> bool:
    cells = gfm_cells(line)
    return bool(cells) and all(SEP_CELL_RE.match(c) for c in cells)


def attr_key(header: str) -> str:
    """D1: the header lowercased, any `(...)` and anything after ` / ` dropped, spaces as `-`;
    `level` renamed `severity`."""
    k = header.split(" / ", 1)[0]
    k = re.sub(r"\([^)]*\)", "", k).strip().lower()
    k = re.sub(r"\s+", "-", k)
    return RENAMED.get(k, k)


def slug(text: str) -> str:
    """D1: lowercase; drop inline-code marks; drop `'s` at the end of a word; each run of
    characters outside `[a-z0-9.]` as `-`; `-` trimmed at both ends."""
    s = text.lower().replace("`", "")
    s = re.sub(r"'s\b", "", s)
    s = re.sub(r"[^a-z0-9.]+", "-", s)
    return s.strip("-")


def bold_lead(cell: str) -> "str | None":
    m = re.match(r"^\*\*(.+?)\*\*", cell)
    return m.group(1).strip() if m else None


def unfenced(lines: "list[str]") -> "set[int]":
    out, fence = set(), ""
    for i, ln in enumerate(lines):
        m = FENCE_RE.match(ln)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = ""
            continue
        if m:
            fence = m.group(1)
            continue
        out.add(i)
    return out


def section_span(lines: "list[str]", anchor: str, doc: str) -> "tuple[int, int]":
    """[start, end) of the section the heading `{#anchor}` owns: up to the next heading of any
    level (a subsection owns its own view, SPEC §10a)."""
    ok = unfenced(lines)
    heads = [i for i in sorted(ok) if HEADING_RE.match(lines[i])]
    for k, i in enumerate(heads):
        m = HEADING_ANCHOR_RE.search(lines[i])
        if m and m.group(1) == anchor:
            end = heads[k + 1] if k + 1 < len(heads) else len(lines)
            return i, end
    raise Refused(f"{doc}#{anchor}: no heading with that anchor (the section holds neither its "
                  "table nor its view)")


def find_table(lines: "list[str]", t: Table) -> "tuple[str, int, int]":
    """('view', i, i) when the section holds a view marker; ('table', a, b) for its table's
    lines [a, b); refused when it holds neither, or more than one table with its id column."""
    a, b = section_span(lines, t.section, Path(t.doc).name)
    ok = unfenced(lines)
    if any(i in ok and VIEW_RE.match(lines[i]) for i in range(a, b)):
        return "view", a, a
    found = []
    i = a + 1
    while i < b:
        if i in ok and lines[i].lstrip().startswith("|") and i + 1 < b \
                and is_separator(lines[i + 1]):
            j = i + 2
            while j < b and lines[j].lstrip().startswith("|"):
                j += 1
            head = gfm_cells(lines[i])
            if head and head[0].lower() == t.id_col:
                found.append((i, j))
            i = j
            continue
        i += 1
    if not found:
        raise Refused(f"{Path(t.doc).name}#{t.section}: the section holds neither its table "
                      f"(a `{t.id_col}` column) nor its view")
    if len(found) > 1:
        raise Refused(f"{Path(t.doc).name}#{t.section}: {len(found)} tables with a "
                      f"`{t.id_col}` column; one per section")
    return "table", found[0][0], found[0][1]


@dataclass
class Row:
    table: Table
    raw_id: str            # the row-id cell as written
    anchor: str
    title: str
    attrs: "list[tuple[str, str]]"
    expected: tuple        # the view row's cells, as the table reads after D1's link rewrite
    line: int


def read_rows(t: Table, lines: "list[str]", a: int, b: int, doc_id: str
              ) -> "tuple[list[str], list[Row]]":
    """The table's header and rows, each a Row, refused on a cell count that is not the
    header's or a row id that gives no anchor lint takes."""
    doc = Path(t.doc).name
    header = gfm_cells(lines[a])
    for h in header:
        if "," in h or '"' in h:
            raise Refused(f"{doc}#{t.section}: header cell {h!r} cannot be a view label")
    keys = []
    for h in header:
        if h.lower() == t.id_col and t.id_kind in ("anchor", "title"):
            keys.append(None)
            continue
        k = attr_key(h)
        if not KEY_RE.match(k):
            raise Refused(f"{doc}#{t.section}: header cell {h!r} gives no attribute key ({k!r})")
        keys.append(k)
    rows = []
    for n in range(a + 2, b):
        cells = gfm_cells(lines[n])
        rid = cells[0] if cells else ""
        if len(cells) != len(header):
            raise Refused(f"{doc} row {rid} (line {n + 1}): {len(cells)} cells, the header has "
                          f"{len(header)} (an unescaped `|`, even in inline code, splits a cell; "
                          "write it `\\|`)")
        vals = [unescape(c).replace("[[#", f"[[{doc_id}#") for c in cells]
        idcell = vals[0]
        if t.id_kind == "anchor":
            anchor = idcell
            title = (f"Plan {idcell}" if t.plan_title
                     else bold_lead(vals[keys.index("item")]) if "item" in keys else None)
            title = title or anchor
        elif t.id_kind == "title":
            anchor, title = idcell.lower(), idcell
        elif t.id_kind == "task":
            m = re.search(r"\[\[([^\]#|]+)(?:#[^\]]*)?\]\]", idcell)
            if m:
                target = m.group(1).strip()
                anchor = target[len("task-"):] if target.startswith("task-") else target
            else:
                anchor = slug(idcell)
            title = re.sub(r"\[\[([^\]]+)\]\]", r"\1", idcell)
        else:   # release
            plain = idcell.replace("**", "")
            anchor, title = slug(plain), plain
        if not ANCHOR_RE.match(anchor):
            raise Refused(f"{doc} row {rid} (line {n + 1}): the anchor {anchor!r} derived from "
                          "its id cell is not one lint takes ([a-z0-9][a-z0-9._-]*)")
        attrs = [(k, v) for k, v in zip(keys, vals) if k is not None and v != ""]
        rows.append(Row(t, rid, anchor, title, attrs, tuple(vals), n + 1))
    return header, rows


def view_params(t: Table, header: "list[str]") -> str:
    cols = []
    for h in header:
        if h.lower() == t.id_col and t.id_kind == "anchor":
            cols.append("@anchor")
        elif h.lower() == t.id_col and t.id_kind == "title":
            cols.append("@title")
        else:
            cols.append(attr_key(h))
    from_ = posixpath.relpath(f"workflow/{t.rdir}", posixpath.dirname(t.doc)) + "/"
    parts = [f"from={from_}"]
    if t.where:
        parts.append(f"where={t.where}")
    parts.append("cols=" + ",".join(cols))
    if cols != header:
        parts.append('head="' + ",".join(header) + '"')
    parts.append(f"sort={t.sort}")
    return " ".join(parts)


def record_text(row: Row, order: int) -> str:
    t = row.table
    doc_id = f"{t.rdir}/{row.anchor}"
    prefix = TITLE_PREFIX[t.rdir]
    if t.id_kind == "task":
        fm_title = f"{prefix}: {row.title}"
    elif row.title in (row.raw_id, row.raw_id.replace("**", "")) or t.plan_title:
        fm_title = f"{prefix} {row.title if t.id_kind == 'release' else row.raw_id}"
    else:
        fm_title = f"{prefix} {row.raw_id}: {row.title}"
    fm_title = fm_title.replace("\\", "").replace('"', "'")
    body = "".join(f"{k}: {v}\n" for k, v in [("order", str(order)), *row.attrs])
    return (f'---\ngmd: "0.2"\nid: {doc_id}\ntitle: "{fm_title}"\ntags: [{t.node_type}]\n'
            f"metadata:\n  node_type: {t.node_type}\n---\n\n"
            f"# {row.title} {{#{row.anchor}}}\n\n{body}")


def lis_moved(seq: "list[int]") -> "set[int]":
    """The values of `seq` outside one longest increasing subsequence: the rows that moved."""
    n = len(seq)
    best = [1] * n
    prev = [-1] * n
    for i in range(n):
        for j in range(i):
            if seq[j] < seq[i] and best[j] + 1 > best[i]:
                best[i], prev[i] = best[j] + 1, j
    if not n:
        return set()
    k = max(range(n), key=lambda i: (best[i], -i))
    keep = set()
    while k != -1:
        keep.add(seq[k])
        k = prev[k]
    return set(seq) - keep


def migrate(root: Path, dry_run: bool) -> int:
    for d in DOCS:
        if not (root / d).is_file():
            raise Missing(f"view doc {d} is not under {root}")
    lint = load_lint(root)
    texts = {d: (root / d).read_text(encoding="utf-8") for d in DOCS}
    lines = {d: texts[d].splitlines() for d in DOCS}
    doc_ids = {}
    for d in DOCS:
        fm, _b = lint.parse_frontmatter(lines[d])
        if not fm.get("id"):
            raise Missing(f"{d} has no frontmatter id")
        doc_ids[d] = fm["id"]

    out: "list[str]" = []
    todo: "list[tuple[Table, list[str], list[Row], int, int]]" = []
    for t in TABLES:
        kind, a, b = find_table(lines[t.doc], t)
        if kind == "view":
            out.append(f"{t.name}: already a view")
            continue
        header, rows = read_rows(t, lines[t.doc], a, b, doc_ids[t.doc])
        todo.append((t, header, rows, a, b))
    if not todo:
        print("\n".join(out))
        return 0

    # ids: unique per records directory, once lowercased; seed `order` per directory
    seen: "dict[tuple[str, str], Row]" = {}
    orders: "dict[str, int]" = {}
    records: "dict[str, str]" = {}
    for t, _h, rows, _a, _b in todo:
        for r in rows:
            key = (t.rdir, r.anchor)
            if key in seen:
                o = seen[key]
                how = ("the same id" if o.raw_id == r.raw_id else "an id equal once lowercased")
                raise Refused(f"{Path(t.doc).name} row {r.raw_id} (line {r.line}): "
                              f"{Path(o.table.doc).name} row {o.raw_id} (line {o.line}) has "
                              f"{how}: duplicate id {t.rdir}/{r.anchor}")
            seen[key] = r
            rel = f"workflow/{t.rdir}/{r.anchor}.md"
            if (root / rel).exists():
                raise Refused(f"{Path(t.doc).name} row {r.raw_id}: {rel} exists already; "
                              "a record is never overwritten")
            orders[t.rdir] = orders.get(t.rdir, 0) + 10
            records[rel] = record_text(r, orders[t.rdir])

    # the new docs: each table replaced by its marker, render and end marker; gmd: 0.2
    new_lines = {d: list(lines[d]) for d in DOCS}
    scratch = Path(tempfile.mkdtemp(prefix="records-migrate-"))
    try:
        (scratch / ".git").mkdir()
        for rel, text in records.items():
            p = scratch / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        for d in DOCS:
            (scratch / d).parent.mkdir(parents=True, exist_ok=True)
            (scratch / d).write_text(texts[d], encoding="utf-8")
        # bottom-up per doc, so earlier spans keep their indexes
        moved_lines: "list[str]" = []
        counts: "dict[str, str]" = {}
        for t, header, rows, a, b in sorted(todo, key=lambda x: (x[0].doc, -x[3])):
            params = view_params(t, header)
            lint._DOC_CACHE.clear()
            try:
                region = lint.render_view(scratch / t.doc, lint.parse_view_params(params))
            except lint.ViewError as e:
                raise Refused(f"{t.name}: its view does not render: [{e.code}] {e.msg}") from e
            got = [tuple(unescape(c) for c in gfm_cells(ln)) for ln in region
                   if ln.startswith("|") and not is_separator(ln)]
            want = [r.expected for r in rows]
            if t.date:
                di = header.index(t.date)
                order = sorted(range(len(rows)), key=lambda i: lint._natural(want[i][di]))
                for i in sorted(lis_moved(order)):
                    moved_lines.append(f"moved: {rows[i].raw_id} ({t.name}: by {t.date}, "
                                       f"{want[i][di]})")
                want = [want[i] for i in order]
            if not got or got[0] != tuple(header):
                raise Refused(f"{t.name}: the view's header {got[:1]} is not the table's")
            for k, (g, w) in enumerate(zip(got[1:], want)):
                if g != w:
                    diff = next(i for i in range(max(len(g), len(w)))
                                if i >= len(g) or i >= len(w) or g[i] != w[i])
                    raise Refused(f"{t.name} row {w[0]}: the view's row {k + 1} differs from the "
                                  f"table's at column {header[diff] if diff < len(header) else diff}"
                                  f": {g[diff] if diff < len(g) else None!r} != "
                                  f"{w[diff] if diff < len(w) else None!r}")
            if len(got) - 1 != len(want):
                raise Refused(f"{t.name}: the view has {len(got) - 1} rows, the table "
                              f"{len(want)}")
            block = [f"<!-- gmd:view {params} -->", *region, "<!-- gmd:view-end -->"]
            new_lines[t.doc][a:b] = block
            counts[t.name] = f"{t.name}: {len(rows)} rows -> {len(rows)} records"
        for t, *_r in todo:
            out.append(counts[t.name])
        out.extend(moved_lines)
        new_texts = {}
        for d in DOCS:
            if new_lines[d] == lines[d]:
                continue
            nl = new_lines[d]
            for i, ln in enumerate(nl[:40]):
                if ln.strip() == '---' and i > 0:
                    break
                if re.match(r'^gmd:\s*"?0\.1"?\s*$', ln):
                    nl[i] = 'gmd: "0.2"'
                    break
            new_texts[d] = "\n".join(nl) + ("\n" if texts[d].endswith("\n") else "")
        # the scratch docs, rendered, must lint as views equal to their render
        for d, text in new_texts.items():
            (scratch / d).write_text(text, encoding="utf-8")
        lint._DOC_CACHE.clear()
        for d in new_texts:
            doc, _issues = lint.parse_doc(scratch / d)
            for issue in lint.view_issues(doc):
                raise Refused(f"{d}: line {issue.line}: [{issue.code}] {issue.msg}")
    finally:
        shutil.rmtree(scratch, ignore_errors=True)

    if not dry_run:
        for rel, text in records.items():
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        for d, text in new_texts.items():
            (root / d).write_text(text, encoding="utf-8")
    print("\n".join(out + (["dry run: nothing written"] if dry_run else [])))
    return 0


def main(argv: "list[str] | None" = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=REPO,
                    help="the checkout to migrate (default: this script's repo)")
    ap.add_argument("--dry-run", action="store_true", help="compare and print; write nothing")
    a = ap.parse_args(argv)
    root = a.root.resolve()
    if not root.is_dir():
        print(f"records-migrate: no such checkout {root}", file=sys.stderr)
        return 2
    try:
        return migrate(root, a.dry_run)
    except Missing as e:
        print(f"records-migrate: {e}", file=sys.stderr)
        return 2
    except Refused as e:
        print(f"records-migrate: refused: {e}; nothing written", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
