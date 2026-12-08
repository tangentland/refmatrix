#!/usr/bin/env python3
"""Rewrite colon-form edge attributes (`{k: "v"}`) into GMD's `{k=v}` grammar.

WHY (task 35.0 D2b `#d2-colon-rewrite`, L574 (5), L575). Forty `rel:` lines in 24 docs carried
qualifiers in a colon form (`{ruling: "L130"}`, `{bug: "bug-196"}`) that neither parser reads, so
plan 36's store (36.8) would hold nothing for them. The lead ruled that a migration rewrites them;
`scripts/check-gmd-parity.py`'s `[edge-attrs-unread]` keeps the class from coming back.

    gmd-rewrite-colon-edge-attrs.py [--dry-run] PATH...

For every `rel:` line outside fences whose `{...}` tail does not parse whole under the attribute
grammar:

- a tail that parses whole as colon pairs (`k: "v", k2: v2`) is rewritten `{k=v k2="v2"}`: values
  verbatim, bare when a run of non-space characters without `"`, `{` or `}`, quoted otherwise;
- the row keys `ruling`, `bug`, `bugs` and `rows` become `row`; every other key stays; a list value
  stays one attribute (`{rows: "L312, L313"}` -> `{row="L312, L313"}`);
- lines with one identity `(owner, verb, target)` (the owner is the nearest anchored heading)
  whose attributes other than `row` are equal become one line, at the first line's place, with
  the `row` values joined by `, ` in document order (the store keys one edge per identity, so
  without the merge a row would be lost); lines of one identity whose other attributes differ
  are left and named, never merged by guess;
- a line is rewritten only when the new tail parses back to the old pairs after the rename (for a
  merge, with the rows joined); any other unparsed tail is printed, counted and left.

Prints one line per change and per line left, then `rewritten <n> line(s), merged <m>, left <k>`.
Exit 0; 2 on a usage error. A file it cannot read is printed and counted as left.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

REL_RE = re.compile(
    r"^rel:\s+([a-z][a-z0-9-]*)\s*->\s*(\S+(?:\s+\S+)*?)(?:\s*\{([^}]*)\})?\s*$")
ATTR_LIST_RE = re.compile(r'([a-zA-Z_][\w-]*)=("[^"]*"|\[[^\]]*\]|\S+)')
ID_RE = re.compile(r"\{#([a-z0-9][a-z0-9._/-]*)([^}]*)\}")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
FENCE_RE = re.compile(r"^(```|~~~)")
INLINE_CODE_RE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")
COLON_PAIR_RE = re.compile(r'\s*([A-Za-z_][\w-]*)\s*:\s*("[^"]*"|[^,"]*?)\s*(?:,|$)')
ROW_KEYS = {"ruling", "bug", "bugs", "rows"}
BARE_RE = re.compile(r'^[^\s"{}]+$')


def parse_whole(tail: str) -> "list[tuple[str, str]] | None":
    """The attribute grammar's pairs, or None when the tail does not parse whole."""
    pairs, pos = [], 0
    for m in ATTR_LIST_RE.finditer(tail):
        if tail[pos:m.start()].strip():
            return None
        pairs.append((m.group(1), m.group(2).strip().strip('"')))
        pos = m.end()
    return pairs if not tail[pos:].strip() else None


def parse_colon(tail: str) -> "list[tuple[str, str]] | None":
    """`k: "v", k2: v2` pairs, or None when the tail is not wholly in that form."""
    pairs, pos, text = [], 0, tail.strip()
    while pos < len(text):
        m = COLON_PAIR_RE.match(text, pos)
        if not m or m.end() == pos:
            return None
        v = m.group(2)
        pairs.append((m.group(1), v[1:-1] if v.startswith('"') else v.strip()))
        pos = m.end()
    return pairs or None


def fmt_value(v: str) -> "str | None":
    if BARE_RE.match(v):
        return v
    if '"' in v or "}" in v or "\n" in v:
        return None
    return f'"{v}"'


def fmt_tail(pairs: "list[tuple[str, str]]") -> "str | None":
    out = []
    for k, v in pairs:
        fv = fmt_value(v)
        if fv is None:
            return None
        out.append(f"{k}={fv}")
    return " ".join(out)


def rewrite_file(path: Path, *, dry_run: bool, report) -> "tuple[int, int, int]":
    """(lines rewritten, lines merged away, lines left)."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        report(f"left {path}: cannot read ({type(e).__name__}: {e})")
        return 0, 0, 1
    lines = text.split("\n")
    owner = ""
    in_code = False
    cands = []  # (index, verb, target, renamed pairs, match)
    left = 0
    for i, line in enumerate(lines):
        if FENCE_RE.match(line.strip()):
            in_code = not in_code
            continue
        if in_code:
            continue
        if HEADING_RE.match(line):
            m = ID_RE.search(INLINE_CODE_RE.sub(lambda x: " " * len(x.group(0)), line))
            if m:
                owner = m.group(1)
            continue
        if not line.startswith("rel:"):
            continue
        m = REL_RE.match(line)
        if not m or m.group(3) is None or parse_whole(m.group(3)) is not None:
            continue
        pairs = parse_colon(m.group(3))
        if pairs is None:
            report(f"left {path}:{i + 1}: the tail {{{m.group(3)}}} is not colon pairs")
            left += 1
            continue
        renamed = [("row" if k in ROW_KEYS else k, v) for k, v in pairs]
        if len({k for k, _v in renamed}) != len(renamed):
            report(f"left {path}:{i + 1}: two keys become one after the row rename: "
                   f"{{{m.group(3)}}}")
            left += 1
            continue
        cands.append((i, (owner, m.group(1), m.group(2).strip()), renamed, m))
    groups: dict = {}
    for c in cands:
        groups.setdefault(c[1], []).append(c)
    new_tail: dict[int, str] = {}
    drop: set[int] = set()
    rewritten = merged = 0
    for ident, members in groups.items():
        rest = [[(k, v) for k, v in pairs if k != "row"] for _i, _id, pairs, _m in members]
        if any(r != rest[0] for r in rest[1:]):
            for i, _id, _p, _m in members:
                report(f"left {path}:{i + 1}: one identity (#{ident[0] or 'root'} rel: "
                       f"{ident[1]} -> {ident[2]}) on {len(members)} lines whose other "
                       "attributes differ: not merged by guess")
                left += 1
            continue
        rows = [v for _i, _id, pairs, _m in members for k, v in pairs if k == "row"]
        first = members[0]
        pairs = list(first[2])
        if len(members) > 1:
            joined = ", ".join(rows)
            if any(k == "row" for k, _v in pairs):
                pairs = [(k, joined if k == "row" else v) for k, v in pairs]
            else:
                pairs = [("row", joined)] + pairs
        tail = fmt_tail(pairs)
        if tail is None or parse_whole(tail) != pairs:
            for i, _id, _p, _m in members:
                report(f"left {path}:{i + 1}: a value cannot be written in the grammar "
                       "(it holds `\"` or `}`)")
                left += 1
            continue
        new_tail[first[0]] = tail
        rewritten += 1
        for i, _id, _p, _m in members[1:]:
            drop.add(i)
            merged += 1
    out = []
    for i, line in enumerate(lines):
        if i in drop:
            report(f"merged {path}:{i + 1} into the line above it of the same identity")
            continue
        if i in new_tail:
            m = REL_RE.match(line)
            new = line[:m.start(3) - 1] + "{" + new_tail[i] + "}" + line[m.end(3) + 1:]
            report(f"rewrote {path}:{i + 1}: {{{m.group(3)}}} -> {{{new_tail[i]}}}")
            out.append(new)
            continue
        out.append(line)
    if (new_tail or drop) and not dry_run:
        path.write_text("\n".join(out), encoding="utf-8")
    return rewritten, merged, left


def main(argv: list[str]) -> int:
    dry = "--dry-run" in argv
    paths = [a for a in argv if a != "--dry-run"]
    if not paths or any(a.startswith("--") for a in paths):
        print("usage: gmd-rewrite-colon-edge-attrs.py [--dry-run] PATH...", file=sys.stderr)
        return 2
    files: list[Path] = []
    for a in paths:
        p = Path(a)
        if p.is_dir():
            files.extend(sorted(x for x in p.rglob("*.md") if x.is_file()))
        elif p.is_file():
            files.append(p)
        else:
            print(f"gmd-rewrite-colon-edge-attrs: no such path: {a}", file=sys.stderr)
            return 2
    total = [0, 0, 0]
    for f in files:
        r = rewrite_file(f, dry_run=dry, report=print)
        total = [a + b for a, b in zip(total, r)]
    print(f"rewritten {total[0]} line(s), merged {total[1]}, left {total[2]}"
          + (" (dry run: nothing written)" if dry else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
