#!/usr/bin/env python3
"""gmd section / attr / edge / view — read and write one section of a GMD doc.

WHY (refmatrix task 35.0, GMD 0.2, 2026-12-08). A bookkeeping edit read and rewrote a whole
table: one ~3,500 character cell, edited by exact string replacement. GMD 0.2 makes a record a
section with `key: value` lines and `rel:` edges; this tool reads or replaces one section, one
attribute or one edge, and renders views. An edit to a GMD doc is a graph mutation (a stray fence
once deleted a node), so every write proves it changed only what it was asked to change: the
write contract of SPEC §6b, implemented here once for the shell, other projects and rmx's verb.

Addressing is `FILE#ANCHOR` (SPEC §6a, the extent rules). Exit codes, for every subcommand:
0 written or no-op, 1 refused (the reason is printed), 2 an invocation error.

Stdlib only, Python 3.9 (`/usr/bin/python3` on macOS): no `match`, no API newer than 3.9. The
linter is the sibling `lint.py`, imported by path; it imports no sibling module.

Usage:
  gmd section get FILE#ANCHOR [--max-bytes N] [--json]
  gmd section set FILE#ANCHOR --content-file PATH|- [--apply --base HEX]
                  [--drop-anchor ID]... [--drop-edge EDGE]... [--max-bytes N]
                  [--lint-timeout S] [--lock-wait S] [--json]
  gmd attr get  FILE#ANCHOR [KEY]
  gmd attr set  FILE#ANCHOR KEY=VALUE... [--unset KEY]... [--dry-run] [--lint-timeout S]
                [--lock-wait S]
  gmd edge get  FILE#ANCHOR [VERB] [--json]
  gmd edge set  FILE#ANCHOR VERB TARGET [KEY=VALUE...] [--unset KEY]... [--dry-run]
                [--lint-timeout S] [--lock-wait S] [--json]
  gmd edge rm   FILE#ANCHOR VERB TARGET [--dry-run] [--lint-timeout S] [--lock-wait S] [--json]
  gmd view render PATH... [--dry-run] [--lock-wait S]
  gmd view show FILE
"""
from __future__ import annotations

import difflib
import hashlib
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load_lint():
    name = "_gmd_section_lint"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, HERE / "lint.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod  # dataclasses resolve their module by name
    spec.loader.exec_module(mod)
    return mod


lint = _load_lint()

DEFAULT_MAX_BYTES = 16000
DEFAULT_LINT_TIMEOUT = 60.0
DEFAULT_LOCK_WAIT = 10.0
# Characters `str.splitlines()` breaks on besides `\n` (SPEC §6a): lint numbers lines with
# `splitlines()`, extents and hashes are byte spans on `\n`, so a file holding one is refused.
_BREAKS = {"\r": "CR", "\x0b": "\\x0b", "\x0c": "\\x0c", "\x1c": "\\x1c", "\x1d": "\\x1d",
           "\x1e": "\\x1e", "\x85": "\\x85", " ": "U+2028", " ": "U+2029"}
_AUTO_ID_RE = re.compile(r"^_h\d+(?:_\d+)?$")
_LIST_MARKER_RE = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])(?:\s|$)")


class Refused(Exception):
    """Exit 1: refused, with the reason."""


class Usage(Exception):
    """Exit 2: an invocation error."""


# ---- reading a doc ------------------------------------------------------------------------------

class Text:
    """A GMD doc read for addressing: its bytes, its `\\n` lines and lint's parse."""

    def __init__(self, path: Path, data: bytes, doc, lint_issues) -> None:
        self.path = path
        self.data = data
        self.text = data.decode("utf-8")
        self.lines = self.text.split("\n")
        if self.lines and self.lines[-1] == "" and self.text.endswith("\n"):
            self.lines = self.lines[:-1]
        self.doc = doc
        self.lint_issues = lint_issues
        # byte offset of the start of each line (1-based index -> offset); plus the end
        self.starts = [0]
        off = 0
        for ln in self.lines:
            off += len(ln.encode("utf-8")) + 1
            self.starts.append(off)
        self._fence_mask()

    def _fence_mask(self) -> None:
        """Per line (1-based): 'delim' for a fence line, 'code' inside a fence, '' otherwise.
        Frontmatter lines are ''. Fenced lines never end an extent (SPEC §6a)."""
        mask = [""] * (len(self.lines) + 1)
        in_code = False
        for i in range(self.doc.body_start, len(self.lines)):
            ln = self.lines[i]
            if lint.CODE_FENCE_RE.match(ln.strip()):
                mask[i + 1] = "delim"
                in_code = not in_code
                continue
            if in_code:
                mask[i + 1] = "code"
        self.mask = mask

    def span_bytes(self, a: int, b: int) -> bytes:
        return self.data[self.starts[a - 1]:min(self.starts[b], len(self.data))]


def read_text(path: Path) -> Text:
    """Read a doc for addressing, with D3's refusals: exit 2 when it cannot be read, exit 1
    when it is not UTF-8, holds a line break other than `\\n`, or is not GMD to lint."""
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        raise Usage(f"no such file: {path}")
    except OSError as e:
        raise Usage(f"cannot read {path}: {type(e).__name__}: {e}")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as e:
        raise Refused(f"{path}: not UTF-8 ({e})")
    for ch, name in _BREAKS.items():
        if ch in text:
            line = text[:text.index(ch)].count("\n") + 1
            raise Refused(f"{path}:{line}: holds a {name} line break; extents and hashes are "
                          "byte spans on \\n, so a file with another line break is not "
                          "addressed")
    doc, issues = lint.parse_doc(path)
    if doc.gmd_version is None:
        raise Refused(f"{path}: not a GMD doc (lint does not treat it as GMD: no `gmd:` "
                      "frontmatter)")
    return Text(path, data, doc, issues)


def split_ref(ref: str) -> "tuple[Path, str]":
    path, sep, anchor = ref.rpartition("#")
    if not sep or not path:
        raise Usage(f"a ref is FILE#ANCHOR; got {ref!r} (no `#`)")
    return Path(path), anchor


def _anchor_lines(t: Text, anchor: str) -> "tuple[list[int], list[int]]":
    """(lines outside fences whose registered id is `anchor`, lines inside fences carrying
    `{#anchor}`): the lint registration rule (first id of a line; none on `rel:` or attribute
    lines)."""
    attr_lines = {ln for _h, (_a, found, _r) in t.doc.blocks.items() for ln, _k, _v in found}
    out, fenced = [], []
    for i in range(t.doc.body_start, len(t.lines)):
        ln = t.lines[i]
        scan = lint.strip_inline_code(ln)
        ms = list(lint.ID_RE.finditer(scan if t.mask[i + 1] != "delim" else ln))
        if not ms:
            continue
        if t.mask[i + 1]:
            if any(m.group(1) == anchor for m in ms):
                fenced.append(i + 1)
            continue
        if ln.startswith("rel:") or (i + 1) in attr_lines:
            continue
        if ms[0].group(1) == anchor:
            out.append(i + 1)
    return out, fenced


def top_level_anchors(t: Text) -> list[str]:
    hs = [(lv, a) for _l, lv, a, _t in t.doc.headings if a]
    if not hs:
        return sorted(t.doc.node_ids)
    lo = min(lv for lv, _a in hs)
    return [a for lv, a in hs if lv <= lo + 1]


def locate(t: Text, anchor: str) -> int:
    """The line an addressable anchor sits on, or a named refusal (SPEC §6a)."""
    if not anchor:
        raise Refused(f"{t.path}: an empty anchor; the doc's top-level anchors: "
                      + ", ".join(f"#{a}" for a in top_level_anchors(t)))
    if anchor == "__root__" or _AUTO_ID_RE.match(anchor):
        raise Refused(f"{t.path}#{anchor}: not addressable (`__root__` and auto `_hN` ids are "
                      "not stable)")
    lines, fenced = _anchor_lines(t, anchor)
    if len(lines) > 1:
        raise Refused(f"{t.path}#{anchor}: the anchor is carried twice, at lines "
                      + " and ".join(str(n) for n in lines))
    if not lines:
        if fenced:
            raise Refused(f"{t.path}#{anchor}: not addressable: `{{#{anchor}}}` sits inside a "
                          f"fence (line {fenced[0]})")
        close = difflib.get_close_matches(anchor, list(t.doc.node_ids), n=5)
        raise Refused(f"{t.path}#{anchor}: unknown anchor"
                      + (f"; close: {', '.join('#' + c for c in close)}" if close else ""))
    return lines[0]


# ---- extents (SPEC §6a) -------------------------------------------------------------------------

def _indent(ln: str) -> int:
    return len(ln) - len(ln.lstrip(" \t"))


def _is_heading(t: Text, n: int) -> bool:
    return not t.mask[n] and bool(lint.HEADING_RE.match(t.lines[n - 1]))


def extent(t: Text, n: int) -> "tuple[str, int, int, int]":
    """(kind, first line, last line, level) of the node anchored on line `n`."""
    ln = t.lines[n - 1]
    total = len(t.lines)
    hm = lint.HEADING_RE.match(ln)
    if hm:
        level = len(hm.group(1))
        last = n
        for j in range(n + 1, total + 1):
            if _is_heading(t, j) and len(lint.HEADING_RE.match(t.lines[j - 1]).group(1)) <= level:
                break
            if t.lines[j - 1].strip() or t.mask[j]:
                last = j
        return "heading", n, last, level
    parent_level = 0
    for _l, lv, _a, _t in t.doc.headings:
        if _l < n:
            parent_level = lv
    level = parent_level + 1
    if ln.lstrip().startswith("|"):
        return "block", n, n, level
    mm = _LIST_MARKER_RE.match(ln)
    if mm:
        base = _indent(ln)
        last = n
        prev_blank = False
        for j in range(n + 1, total + 1):
            s = t.lines[j - 1]
            if t.mask[j] == "code":
                last, prev_blank = j, False
                continue
            if not s.strip():
                prev_blank = True
                continue
            shallow = _indent(s) <= base
            if shallow and (_LIST_MARKER_RE.match(s) or lint.HEADING_RE.match(s)
                            or t.mask[j] == "delim" or s.lstrip().startswith("|")
                            or s.startswith("rel:") or prev_blank):
                break
            last, prev_blank = j, False
        return "block", n, last, level

    def ends(j: int) -> bool:
        s = t.lines[j - 1]
        return (not s.strip()) or bool(t.mask[j]) or bool(lint.HEADING_RE.match(s))

    a = n
    while a - 1 > t.doc.body_start and not ends(a - 1):
        a -= 1
    b = n
    while b + 1 <= total and not ends(b + 1):
        b += 1
    return "block", a, b, level


def children(t: Text, a: int, b: int, level: int) -> list[dict]:
    """The anchored headings directly under a heading section."""
    out = []
    cur = None
    for hl, lv, anc, title in t.doc.headings:
        if hl <= a or hl > b or lv <= level:
            continue
        if cur is None or lv <= cur:
            cur = lv
            if anc:
                _k, ca, cb, _l = extent(t, hl)
                out.append({"anchor": anc, "title": title, "line": hl,
                            "bytes": len(t.span_bytes(ca, cb))})
    return out


def section(t: Text, anchor: str) -> dict:
    n = locate(t, anchor)
    kind, a, b, level = extent(t, n)
    data = t.span_bytes(a, b)
    return {"anchor": anchor, "kind": kind, "level": level, "lines": [a, b],
            "bytes": len(data), "sha": hashlib.sha256(data).hexdigest(),
            "text": data.decode("utf-8"),
            "children": children(t, a, b, level) if kind == "heading" else []}


def _prefix(text: str, budget: int) -> str:
    """The longest whole-line prefix of `text` within `budget` bytes."""
    out, used = [], 0
    for ln in text.splitlines(True):
        n = len(ln.encode("utf-8"))
        if used + n > budget:
            break
        out.append(ln)
        used += n
    return "".join(out)


# ---- the record view of a node ------------------------------------------------------------------

def node_attrs(t: Text, anchor: str) -> dict:
    return dict(t.doc.attrs.get(anchor) or {})


def owned_edges(t: Text, anchor: str) -> list[dict]:
    """The edges a heading owns (D2b identity), one per target, in document order."""
    out = []
    for ln, owner, verb, target in t.doc.edges:
        if owner == anchor:
            out.append({"verb": verb, "target": target,
                        "attrs": dict(t.doc.rel_attrs.get(ln) or {}), "line": ln})
    return out


def owned_rel_lines(t: Text, anchor: str) -> list[int]:
    return [ln for ln, _v, _t in t.doc.rels if t.doc.rel_owner.get(ln) == anchor]


# ---- argv ---------------------------------------------------------------------------------------

def _opts(argv: list[str], flags: dict) -> "tuple[list[str], dict]":
    """Split argv into positionals and options. `flags`: name -> 'bool' | 'one' | 'many'."""
    pos: list[str] = []
    opt: dict = {k: ([] if v == "many" else (False if v == "bool" else None))
                 for k, v in flags.items()}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a.startswith("--"):
            name, eq, val = a.partition("=")
            if name not in flags:
                raise Usage(f"unknown option {name}")
            kind = flags[name]
            if kind == "bool":
                if eq:
                    raise Usage(f"{name} takes no value")
                opt[name] = True
                i += 1
                continue
            if not eq:
                if i + 1 >= len(argv):
                    raise Usage(f"{name} needs a value")
                val = argv[i + 1]
                i += 1
            if kind == "many":
                opt[name].append(val)
            else:
                opt[name] = val
            i += 1
            continue
        pos.append(a)
        i += 1
    return pos, opt


def _number(opt: dict, name: str, default: float, *, integer: bool = False) -> float:
    raw = opt.get(name)
    if raw is None:
        return default
    try:
        v = int(raw) if integer else float(raw)
    except ValueError:
        raise Usage(f"{name} takes a number; got {raw!r}")
    if v < 0:
        raise Usage(f"{name} must not be negative; got {raw}")
    return v


# ---- commands: reads ----------------------------------------------------------------------------

def cmd_section_get(argv: list[str]) -> int:
    pos, opt = _opts(argv, {"--max-bytes": "one", "--json": "bool"})
    if len(pos) != 1:
        raise Usage("gmd section get FILE#ANCHOR [--max-bytes N] [--json]")
    budget = int(_number(opt, "--max-bytes", DEFAULT_MAX_BYTES, integer=True))
    path, anchor = split_ref(pos[0])
    t = read_text(path)
    s = section(t, anchor)
    whole = s["text"]
    text = whole if budget == 0 else _prefix(whole, budget)
    truncated = text != whole
    if opt["--json"]:
        out = dict(s)
        out["text"] = text
        out["truncated"] = truncated
        print(json.dumps(out, indent=2, ensure_ascii=False))
    else:
        sys.stdout.write(text)
    a, b = s["lines"]
    print(f"gmd section: {path}:{a}-{b} #{anchor} {s['bytes']} B sha {s['sha'][:12]}",
          file=sys.stderr)
    if truncated:
        kids = ", ".join(f"#{c['anchor']} ({c['bytes']} B)" for c in s["children"])
        print(f"truncated at {len(text.encode('utf-8'))} of {s['bytes']} B; --max-bytes 0 reads "
              f"it whole; children: {kids or '-'}", file=sys.stderr)
    return 0


def cmd_attr_get(argv: list[str]) -> int:
    pos, _opt = _opts(argv, {})
    if len(pos) not in (1, 2):
        raise Usage("gmd attr get FILE#ANCHOR [KEY]")
    path, anchor = split_ref(pos[0])
    t = read_text(path)
    locate(t, anchor)
    attrs = node_attrs(t, anchor)
    if len(pos) == 2:
        key = pos[1]
        if key not in attrs:
            raise Refused(f"{path}#{anchor} carries no attribute `{key}`")
        print(attrs[key])
        return 0
    for k, v in attrs.items():
        print(f"{k}: {v}")
    return 0


def cmd_edge_get(argv: list[str]) -> int:
    pos, opt = _opts(argv, {"--json": "bool"})
    if len(pos) not in (1, 2):
        raise Usage("gmd edge get FILE#ANCHOR [VERB] [--json]")
    path, anchor = split_ref(pos[0])
    t = read_text(path)
    locate(t, anchor)
    verb = pos[1] if len(pos) == 2 else None
    if opt["--json"]:
        edges = [e for e in owned_edges(t, anchor) if verb is None or e["verb"] == verb]
        print(json.dumps({"anchor": anchor, "edges": edges}, indent=2, ensure_ascii=False))
        return 0
    for ln, v, _tg in t.doc.rels:
        if t.doc.rel_owner.get(ln) == anchor and (verb is None or v == verb):
            print(t.lines[ln - 1])
    return 0


COMMANDS = {
    ("section", "get"): cmd_section_get,
    ("attr", "get"): cmd_attr_get,
    ("edge", "get"): cmd_edge_get,
}


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(__doc__, file=sys.stderr)
        return 2
    fn = COMMANDS.get((argv[1], argv[2]))
    if fn is None:
        print(f"gmd {argv[1]}: unknown action {argv[2]!r}", file=sys.stderr)
        return 2
    try:
        return fn(argv[3:])
    except Usage as e:
        print(f"gmd {argv[1]} {argv[2]}: {e}", file=sys.stderr)
        return 2
    except Refused as e:
        print(f"gmd {argv[1]} {argv[2]}: refused: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
