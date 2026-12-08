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

Streams (refmatrix task 35.4 D3, the rule a caller reads): on exit 0 stdout holds the result (with
`--json`, exactly one JSON object); on exit 1 or 2 the reason is on stderr, whole, and stdout is
empty. `attr get --json` prints `{anchor, kind, gmd, attrs, inline}`; `attr set --json` prints
`{changed, applied, diff, attrs, sha}`, where `attrs` is the node's pairs after the call (on a dry
run, the pairs the write would leave) and `sha` the section's sha after the call (on a dry run or a
no-op, the current one), so it can be the `--base` of a following `section set`.

Stdlib only, Python 3.9 (`/usr/bin/python3` on macOS): no `match`, no API newer than 3.9. The
linter is the sibling `lint.py`, imported by path; it imports no sibling module.

Usage:
  gmd section get FILE#ANCHOR [--max-bytes N] [--json]
  gmd section set FILE#ANCHOR --content-file PATH|- [--apply --base HEX]
                  [--drop-anchor ID]... [--drop-edge EDGE]... [--max-bytes N]
                  [--lint-timeout S] [--lock-wait S] [--json]
  gmd attr get  FILE#ANCHOR [KEY] [--json]
  gmd attr set  FILE#ANCHOR KEY=VALUE... [--unset KEY]... [--dry-run] [--lint-timeout S]
                [--lock-wait S] [--json]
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


def inline_keys(t: Text, anchor: str, n: int) -> list[str]:
    """The keys of the inline list `{#anchor k=v}` on the node's line `n`, in order: the pairs
    `attr set` cannot change (`attr-conflict`). Lint's `attrs` merges them with the block's, so
    they are read again from the line, with lint's own inline grammar."""
    for m in lint.ID_RE.finditer(lint.strip_inline_code(t.lines[n - 1])):
        if m.group(1) == anchor:
            return list(lint.inline_attrs(m.group(2))[0])
    return []


def attr_record(t: Text, anchor: str) -> dict:
    """`attr get --json`'s object (refmatrix task 35.4 `#d3-attr-json`): the node's pairs in
    D2's order (inline first, then the block's; a 0.1 doc's inline pairs only) and the keys that
    come from the inline list."""
    n = locate(t, anchor)
    kind = extent(t, n)[0]
    attrs = node_attrs(t, anchor)
    inline = [k for k in inline_keys(t, anchor, n) if k in attrs]
    return {"anchor": anchor, "kind": kind, "gmd": t.doc.gmd_version, "attrs": attrs,
            "inline": inline}


def cmd_attr_get(argv: list[str]) -> int:
    pos, opt = _opts(argv, {"--json": "bool"})
    if len(pos) not in (1, 2):
        raise Usage("gmd attr get FILE#ANCHOR [KEY] [--json]")
    path, anchor = split_ref(pos[0])
    t = read_text(path)
    rec = attr_record(t, anchor)
    attrs = rec["attrs"]
    if len(pos) == 2:
        key = pos[1]
        if key not in attrs:
            raise Refused(f"{path}#{anchor} carries no attribute `{key}`")
        rec["attrs"] = {key: attrs[key]}
        rec["inline"] = [k for k in rec["inline"] if k == key]
    if opt["--json"]:
        print(json.dumps(rec, indent=2, ensure_ascii=False))
        return 0
    if len(pos) == 2:
        print(attrs[pos[1]])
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


# ---- the write lock (SPEC §6b) ------------------------------------------------------------------

class DirLock:
    """An exclusive `flock` on the resolved file's directory, from reading B0 until the rename.
    Waits at most `wait` seconds, then refuses. A killed toolkit's lock is released by the
    kernel."""

    def __init__(self, directory: Path, wait: float) -> None:
        self.dir = directory
        self.wait = wait
        self.fd = None

    def __enter__(self) -> "DirLock":
        import fcntl
        import time
        self.fd = os.open(str(self.dir), os.O_RDONLY)
        deadline = time.monotonic() + self.wait
        while True:
            try:
                fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return self
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    os.close(self.fd)
                    self.fd = None
                    raise Refused(f"another GMD write holds {self.dir} (waited {self.wait:g} s)")
                time.sleep(0.02)

    def __exit__(self, *exc) -> None:
        if self.fd is not None:
            import fcntl
            fcntl.flock(self.fd, fcntl.LOCK_UN)
            os.close(self.fd)
            self.fd = None


def _locked(path: Path, wait: float) -> DirLock:
    return DirLock(path.resolve().parent, wait)


# ---- the write contract (SPEC §6b) --------------------------------------------------------------

_ISSUE_RE = re.compile(r"^(?P<path>.+?):(?P<line>\d+): (?P<sev>error|warn): \[(?P<code>[^\]]+)\] "
                       r"(?P<msg>.*)$")


def _edge_form(owner: str, verb: str, target: str) -> str:
    return f"#{owner or '__root__'} rel: {verb} -> {target}"


def _norm_edge_form(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip())


def graph_diff(d0, d1) -> dict:
    """Authored anchors, `rel:` edges as a multiset of (owner, verb, target), and `[[...]]`
    mentions, B0 against B1. The owner is the one the store gives the edge (`lint.store_owners`:
    the enclosing heading, an unanchored one as `_h<n>`), not D2b's nearest anchored heading:
    with D2b's, an unanchored heading added above a `rel:` moved the stored edge while the diff
    saw no change (bsd-350 S1, bug-673, the lead's ruling)."""
    from collections import Counter
    a0, a1 = set(d0.node_ids), set(d1.node_ids)

    def edges(d):
        c = Counter()
        attrs: dict = {}
        for ln, owner, verb, target in d.edges:
            key = (d.store_owner.get(ln, owner), verb, target.strip())
            c[key] += 1
            attrs.setdefault(key, dict(d.rel_attrs.get(ln) or {}))
        return c, attrs

    e0, at0 = edges(d0)
    e1, at1 = edges(d1)

    def refs(d):
        c = Counter(r for _l, r, _d, _a, in_rel in d.refs if not in_rel)
        c.update(r for _l, r in d.commit_refs)
        return c

    r0, r1 = refs(d0), refs(d1)
    changed = []
    for key in sorted(set(e0) & set(e1)):
        if at0.get(key) != at1.get(key):
            changed.append({"edge": _edge_form(*key), "old": at0.get(key) or {},
                            "new": at1.get(key) or {}})
    return {
        "anchors": {"dropped": sorted(a0 - a1), "added": sorted(a1 - a0)},
        "rels": {"dropped": sorted(_edge_form(*k) for k in (e0 - e1).elements()),
                 "added": sorted(_edge_form(*k) for k in (e1 - e0).elements()),
                 "changed": changed},
        "refs": {"dropped": sorted((r0 - r1).elements()),
                 "added": sorted((r1 - r0).elements())},
    }


def _mask(msg: str, paths: list[str]) -> str:
    for p in sorted(set(paths), key=len, reverse=True):
        if p:
            msg = msg.replace(p, "<file>")
    return re.sub(r"\d+", "#", msg)


def _lint_findings(path: Path, timeout: float) -> list[tuple[str, str, str]]:
    """The sibling `lint.py --reconcile` on one file, under this interpreter, bounded: its
    findings as (severity, code, message). A timeout, an exit of 2 or no summary line refuses,
    never reads clean."""
    import subprocess
    try:
        p = subprocess.run([sys.executable, str(HERE / "lint.py"), str(path), "--reconcile"],
                           capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise Refused(f"lint of {path} timed out after {timeout:g} s (--lint-timeout)")
    if p.returncode == 2 or "gmd lint:" not in p.stderr:
        raise Refused(f"lint of {path} did not finish (exit {p.returncode}): "
                      f"{(p.stderr.strip().splitlines() or ['no output'])[-1]}")
    out = []
    for ln in p.stdout.splitlines():
        m = _ISSUE_RE.match(ln)
        if m:
            out.append((m.group("sev"), m.group("code"), m.group("msg")))
    return out


def lint_compare(real: Path, cand: Path, timeout: float) -> dict:
    """D4 step 5: lint B0 and the candidate; a finding (severity, code, message with line
    numbers and both paths masked) the candidate has and B0 does not is new. A new error or
    warning refuses, except a new `dangling-doc` (unjudged: the toolkit may miss a corpus the
    repo gate scans)."""
    from collections import Counter
    paths = [str(real), str(cand), real.name, cand.name]
    k0 = Counter((s, c, _mask(m, paths)) for s, c, m in _lint_findings(real, timeout))
    k1 = Counter((s, c, _mask(m, paths)) for s, c, m in _lint_findings(cand, timeout))
    new = sorted((k1 - k0).elements())
    unjudged = [{"severity": s, "code": c, "message": m} for s, c, m in new
                if c == "dangling-doc"]
    judged = [{"severity": s, "code": c, "message": m} for s, c, m in new
              if c != "dangling-doc"]
    return {"new": judged, "unjudged": unjudged}


def _unified(t0: bytes, t1: bytes, name: str, budget: int) -> str:
    a = t0.decode("utf-8").splitlines(True)
    b = t1.decode("utf-8").splitlines(True)
    d = "".join(difflib.unified_diff(a, b, fromfile=f"a/{name}", tofile=f"b/{name}"))
    if budget and len(d.encode("utf-8")) > budget:
        d = _prefix(d, budget) + f"... diff cut at {budget} B (--max-bytes)\n"
    return d


def _candidate(real: Path) -> Path:
    return real.parent / f".{real.name}.{os.getpid()}.tmp"


def _write_candidate(cand: Path, data: bytes, mode: int) -> None:
    """Write B1 to the candidate. `os.write` may write less than asked (a signal, a full disk),
    so it loops on the count: one unlooped call left a truncated candidate that the gates miss
    when the cut falls in trailing prose (bsd-350 M2, bug-676). An `OSError` here is the refusal
    that names it (D4 step 7), not a traceback (bsd-350 M1, bug-676)."""
    try:
        fd = os.open(str(cand), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            view, off = memoryview(data), 0
            while off < len(view):
                n = os.write(fd, view[off:])
                if n <= 0:
                    raise OSError(f"os.write wrote {n} of {len(view) - off} bytes")
                off += n
            os.fsync(fd)
        finally:
            os.close(fd)
        os.chmod(str(cand), mode)
    except OSError as e:
        raise Refused(f"cannot write the candidate {cand}: {type(e).__name__}: {e}")


def contract(t0: Text, b1: bytes, *, drop_anchors=(), drop_edges=(), own_drops=(),
             lint_timeout: float = DEFAULT_LINT_TIMEOUT, target=None) -> "tuple[dict, Path]":
    """Steps 4 and 5 of SPEC §6b on B1, through a candidate beside the file. Returns (result,
    candidate); the caller removes or renames the candidate. Any gate refuses, naming what it
    saw, and removes the candidate."""
    real = t0.path.resolve()
    cand = _candidate(real)
    mode = os.stat(str(real)).st_mode & 0o7777
    try:
        _write_candidate(cand, b1, mode)
        d1, issues1 = lint.parse_doc(cand)
        fence = [i for i in issues1 if i.code == "unclosed-fence"]
        if fence:
            raise Refused(f"the replace leaves an unclosed fence (line {fence[0].line}): every "
                          "heading, anchor and rel: edge after it would stop existing")
        for code in ("duplicate-id", "multi-anchor"):
            before = sum(1 for i in t0.lint_issues if i.code == code)
            after = [i for i in issues1 if i.code == code]
            if len(after) > before:
                raise Refused(f"the replace leaves `{code}`: {after[-1].msg}")
        if target is not None:
            anchor, content = target
            t1 = Text(cand, b1, d1, issues1)
            n1 = locate(t1, anchor)
            _k, a1, z1, _l = extent(t1, n1)
            got = t1.span_bytes(a1, z1)
            if got != content:
                raise Refused(f"#{anchor} located again in the result spans lines {a1}-{z1}, "
                              "not exactly the content (a sibling heading, a level change or a "
                              "split block in the content)")
        g = graph_diff(t0.doc, d1)
        named_a = set(drop_anchors)
        named_e = {_norm_edge_form(e) for e in drop_edges}
        own = {_norm_edge_form(e) for e in own_drops}
        kept_a = sorted(a for a in named_a if a not in g["anchors"]["dropped"])
        dropped_e = {_norm_edge_form(e) for e in g["rels"]["dropped"]}
        kept_e = sorted(e for e in named_e if e not in dropped_e)
        if kept_a or kept_e:
            raise Refused("named as dropped but kept by the replace: "
                          + ", ".join([f"#{a}" for a in kept_a] + kept_e))
        un_a = [a for a in g["anchors"]["dropped"] if a not in named_a]
        un_e = [e for e in g["rels"]["dropped"] if _norm_edge_form(e) not in named_e | own]
        if un_a or un_e:
            parts = [f"anchor #{a} (name it: --drop-anchor {a})" for a in un_a]
            parts += [f"edge {e} (name it: --drop-edge '{e}')" for e in un_e]
            raise Refused("the replace drops graph items it was not asked to drop: "
                          + "; ".join(parts))
        lr = lint_compare(real, cand, lint_timeout)
        if lr["new"]:
            raise Refused("the replace adds lint finding(s): " + "; ".join(
                f"{f['severity']} [{f['code']}] {f['message']}" for f in lr["new"]))
        return {"graph": g, "lint": lr}, cand
    except BaseException:
        try:
            cand.unlink()
        except OSError:
            pass
        raise


def apply_write(t0: Text, cand: Path) -> None:
    """D4 step 7: the file must still be B0; then the candidate (mode set, fsynced) replaces
    the resolved path, so a symlink is written through and stays a link."""
    real = t0.path.resolve()
    try:
        now = real.read_bytes()
        if now != t0.data:
            raise Refused(f"{t0.path} changed since it was read; read it again (a writer that "
                          "takes no lock edited it)")
        os.replace(str(cand), str(real))
    except OSError as e:
        raise Refused(f"the write failed: {type(e).__name__}: {e}; candidate {cand} "
                      f"{'left behind' if cand.exists() else 'removed'}")
    except BaseException:
        try:
            cand.unlink()
        except OSError:
            pass
        raise


def _normalize(content: str) -> str:
    lines = content.split("\n")
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines) + "\n"


def _splice(t: Text, a: int, b: int, content: bytes) -> bytes:
    return t.data[:t.starts[a - 1]] + content + t.data[min(t.starts[b], len(t.data)):]


def _print_result(res: dict, as_json: bool, verb: str) -> None:
    if as_json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return
    if res.get("diff"):
        sys.stdout.write(res["diff"])
    state = ("no change" if not res.get("changed") else
             ("applied" if res.get("applied") else "dry run (nothing written)"))
    extra = f" sha {res['sha'][:12]}" if res.get("sha") else ""
    print(f"gmd {verb}: {state}{extra}", file=sys.stderr)


# ---- commands: section set ----------------------------------------------------------------------

def cmd_section_set(argv: list[str]) -> int:
    pos, opt = _opts(argv, {"--content-file": "one", "--apply": "bool", "--base": "one",
                            "--drop-anchor": "many", "--drop-edge": "many",
                            "--max-bytes": "one", "--lint-timeout": "one", "--lock-wait": "one",
                            "--json": "bool"})
    if len(pos) != 1 or opt["--content-file"] is None:
        raise Usage("gmd section set FILE#ANCHOR --content-file PATH|- [--apply --base HEX] ...")
    budget = int(_number(opt, "--max-bytes", DEFAULT_MAX_BYTES, integer=True))
    lt = _number(opt, "--lint-timeout", DEFAULT_LINT_TIMEOUT)
    wait = _number(opt, "--lock-wait", DEFAULT_LOCK_WAIT)
    cf = opt["--content-file"]
    try:
        raw = sys.stdin.read() if cf == "-" else Path(cf).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise Usage(f"cannot read --content-file {cf}: {e}")
    base = opt["--base"]
    if base is not None and not re.match(r"^[0-9a-f]{12,64}$", base):
        raise Usage(f"--base takes at least 12 hex characters of the section's sha; got {base!r}")
    path, anchor = split_ref(pos[0])
    if not path.exists():
        raise Usage(f"no such file: {path}")
    if opt["--apply"]:
        with _locked(path, wait):
            res = _section_set(path, anchor, raw, base, opt, budget, lt, apply=True)
    else:
        res = _section_set(path, anchor, raw, base, opt, budget, lt, apply=False)
    _print_result(res, opt["--json"], "section set")
    return 0


def _section_set(path: Path, anchor: str, raw: str, base, opt, budget: int, lt: float, *,
                 apply: bool) -> dict:
    t0 = read_text(path)
    s = section(t0, anchor)
    content = _normalize(raw)
    for ch, name in _BREAKS.items():
        if ch in content:
            raise Refused(f"the content holds a {name} line break")
    if content == s["text"]:
        return {"changed": False, "applied": False, "base": s["sha"], "sha": s["sha"]}
    if apply and base is None:
        raise Refused(f"--apply needs --base (at least 12 hex of the current section's sha, "
                      f"from a get or a dry run); the current sha is {s['sha']}")
    if base is not None and not s["sha"].startswith(base):
        raise Refused(f"--base {base} does not match #{anchor}: the section changed; its current "
                      f"sha is {s['sha']}")
    first = content.split("\n", 1)[0]
    if s["kind"] == "heading":
        hm = lint.HEADING_RE.match(first)
        if not hm or len(hm.group(1)) != s["level"] or lint.heading_anchor(first)[0] != anchor:
            raise Refused(f"the content's first line must be a level-{s['level']} heading "
                          f"carrying {{#{anchor}}}; the target anchor is never renamed or "
                          "dropped")
    elif not any((lambda ms: bool(ms) and ms[0].group(1) == anchor)(
            list(lint.ID_RE.finditer(lint.strip_inline_code(ln))))
            for ln in content.split("\n")):
        raise Refused(f"the content does not carry {{#{anchor}}}; the target anchor is never "
                      "renamed or dropped")
    a, b = s["lines"]
    cb = content.encode("utf-8")
    b1 = _splice(t0, a, b, cb)
    res, cand = contract(t0, b1, drop_anchors=opt["--drop-anchor"],
                         drop_edges=opt["--drop-edge"], lint_timeout=lt, target=(anchor, cb))
    out = {"changed": True, "applied": False, "base": s["sha"],
           "diff": _unified(t0.data, b1, path.name, budget), **res}
    if not apply:
        cand.unlink()
        return out
    apply_write(t0, cand)
    out["applied"] = True
    out["sha"] = hashlib.sha256(cb).hexdigest()
    return out


# ---- computed replaces: attr set, edge set, edge rm ---------------------------------------------

_KEY_RE = re.compile(r"^[a-z][a-z0-9_-]*$")
_EDGE_KEY_RE = re.compile(r"^[a-zA-Z_][\w-]*$")
_BARE_RE = re.compile(r'^[^\s"{}]+$')


def _heading_node(t: Text, anchor: str, what: str) -> int:
    n = locate(t, anchor)
    if not lint.HEADING_RE.match(t.lines[n - 1]):
        raise Refused(f"#{anchor} is a paragraph or list-item anchor; {what} are written on an "
                      "anchored heading (a block keeps its inline list `{#id k=v}`)")
    return n


def _run_end(t: Text, h: int) -> "tuple[int | None, int | None, str]":
    """(first, last, kind) of the run right after heading line `h`: kind 'block' (an attribute
    block, its `rel:` lines included), 'rels' (a `rel:`-only run) or 'none'."""
    j = h + 1
    while j <= len(t.lines) and not t.lines[j - 1].strip():
        j += 1
    if j > len(t.lines):
        return None, None, "none"
    first = j
    has_attr = False
    while j <= len(t.lines):
        ln = t.lines[j - 1]
        if not ln.strip() or lint.HEADING_RE.match(ln) or t.mask[j]:
            break
        if ln.startswith("rel:"):
            j += 1
            continue
        am = lint.ATTR_LINE_RE.match(ln)
        if am and am.group(1) != "rel" and t.doc.read_as == "0.2":
            has_attr = True
            j += 1
            continue
        break
    if j == first:
        return None, None, "none"
    return first, j - 1, ("block" if has_attr else "rels")


def _with_new_paragraph(t: Text, h: int, new_lines: list[str]) -> list[str]:
    """Insert `new_lines` as a paragraph right after heading `h`: one blank line, the lines, one
    blank line, then whatever followed the heading (its blank lines normalised to one)."""
    j = h + 1
    while j <= len(t.lines) and not t.lines[j - 1].strip():
        j += 1
    tail = t.lines[j - 1:] if j <= len(t.lines) else []
    return t.lines[:h] + [""] + new_lines + ([""] + tail if tail else [])


def _join(t: Text, lines: list[str]) -> bytes:
    text = "\n".join(lines)
    if t.text.endswith("\n"):
        text += "\n"
    return text.encode("utf-8")


def _computed(t0: Text, b1: bytes, *, own_drops=(), lint_timeout: float, dry: bool,
              budget: int = DEFAULT_MAX_BYTES) -> dict:
    if b1 == t0.data:
        return {"changed": False, "applied": False, "diff": ""}
    res, cand = contract(t0, b1, own_drops=own_drops, lint_timeout=lint_timeout)
    out = {"changed": True, "applied": False,
           "diff": _unified(t0.data, b1, t0.path.name, budget), **res}
    if dry:
        cand.unlink()
        return out
    apply_write(t0, cand)
    out["applied"] = True
    return out


def _parse_kv(items: list[str], key_re, what: str) -> list[tuple[str, str]]:
    out = []
    for it in items:
        k, eq, v = it.partition("=")
        if not eq or not key_re.match(k):
            raise Usage(f"{what} `{k}` does not match the key shape {key_re.pattern}")
        if v == "":
            raise Usage(f"{what} `{k}=` has no value; to remove a key use --unset {k}")
        out.append((k, v))
    return out


def cmd_attr_set(argv: list[str]) -> int:
    pos, opt = _opts(argv, {"--unset": "many", "--dry-run": "bool", "--lint-timeout": "one",
                            "--lock-wait": "one", "--json": "bool"})
    if not pos or (len(pos) == 1 and not opt["--unset"]):
        raise Usage("gmd attr set FILE#ANCHOR KEY=VALUE... [--unset KEY]... [--dry-run]")
    sets = _parse_kv(pos[1:], _KEY_RE, "key")
    for k in opt["--unset"]:
        if not _KEY_RE.match(k):
            raise Usage(f"key `{k}` does not match the key shape {_KEY_RE.pattern}")
    for k, v in sets:
        if "\n" in v or "\r" in v:
            raise Refused(f"the value of `{k}` holds a newline; a value is one line")
    lt = _number(opt, "--lint-timeout", DEFAULT_LINT_TIMEOUT)
    wait = _number(opt, "--lock-wait", DEFAULT_LOCK_WAIT)
    path, anchor = split_ref(pos[0])
    if not path.exists():
        raise Usage(f"no such file: {path}")

    def run() -> dict:
        t0 = read_text(path)
        if t0.doc.read_as != "0.2":
            raise Refused('attributes need gmd: "0.2" (an attribute block is read in 0.2 docs '
                          "only)")
        h = _heading_node(t0, anchor, "attributes")
        lines = list(t0.lines)
        blk = t0.doc.blocks.get(h)
        found = list(blk[1]) if blk else []
        have = {k: ln for ln, k, _v in found}
        for k in opt["--unset"]:
            if k not in have:
                raise Refused(f"#{anchor} has no block attribute `{k}` to --unset")
        first, last, kind = _run_end(t0, h)
        if kind == "block":
            new_block: list[str] = []
            for i in range(first, last + 1):
                ln = lines[i - 1]
                am = lint.ATTR_LINE_RE.match(ln)
                if am and not ln.startswith("rel:"):
                    k = am.group(1)
                    if k in opt["--unset"]:
                        continue
                    hit = [v for kk, v in sets if kk == k]
                    if hit:
                        new_block.append(f"{k}: {hit[-1]}")
                        continue
                new_block.append(ln)
            for k, v in sets:
                if k not in have and f"{k}: {v}" not in new_block:
                    new_block.append(f"{k}: {v}")
            if new_block:
                out_lines = lines[:first - 1] + new_block + lines[last:]
            else:
                # the block's last key went: drop it and one of its bounding blank lines
                after = lines[last:]
                if after and not after[0].strip():
                    after = after[1:]
                elif first - 2 >= h and not lines[first - 2].strip():
                    first -= 1
                out_lines = lines[:first - 1] + after
        else:
            if not sets:
                raise Refused(f"#{anchor} has no attribute block")
            out_lines = _with_new_paragraph(t0, h, [f"{k}: {v}" for k, v in sets])
        res = _computed(t0, _join(t0, out_lines), lint_timeout=lt, dry=opt["--dry-run"])
        # task 35.4 `#d3-attr-json`: the node's pairs after the call and the section's sha after
        # it. An applied write is read back here, inside the lock, so both are the file's; a dry
        # run or a no-op keeps the current sha (a following `section set --base` matches it).
        if res["applied"]:
            t1 = read_text(path)
            res["attrs"] = node_attrs(t1, anchor)
            res["sha"] = section(t1, anchor)["sha"]
        else:
            after = {k: v for k, v in node_attrs(t0, anchor).items() if k not in opt["--unset"]}
            for k, v in sets:
                after[k] = v
            res["attrs"] = after
            res["sha"] = section(t0, anchor)["sha"]
        return res

    if opt["--dry-run"]:
        res = run()
    else:
        with _locked(path, wait):
            res = run()
    _print_result(res, opt["--json"], "attr set")
    return 0


def _edge_target(target: str) -> str:
    if re.match(r"^\[\[[^\[\]]+\]\]$", target) or target.startswith(("http://", "https://")):
        return target
    raise Usage(f"TARGET is a [[...]] reference or a URL; got {target!r}")


def _fmt_attrs(pairs: list[tuple[str, str]]) -> str:
    out = []
    for k, v in pairs:
        if '"' in v or "}" in v or "\n" in v:
            raise Refused(f"the value of `{k}` holds `\"`, `}}` or a newline, which the "
                          "attribute grammar cannot write")
        out.append(f"{k}={v}" if _BARE_RE.match(v) else f'{k}="{v}"')
    return " ".join(out)


def _owned_line(t: Text, anchor: str, verb: str, target: str) -> "int | None":
    hits = []
    for ln, v, _raw in t.doc.rels:
        if t.doc.rel_owner.get(ln) != anchor or v != verb:
            continue
        targets = [tg for l2, _o, _v, tg in t.doc.edges if l2 == ln]
        if target in [x.strip() for x in targets]:
            if len(targets) > 1:
                raise Refused(f"the edge #{anchor} rel: {verb} -> {target} is on line {ln} with "
                              "other targets; splitting the line is `section set`'s, with the "
                              "drop named")
            hits.append(ln)
    return hits[0] if hits else None


def cmd_edge_set(argv: list[str], *, rm: bool = False) -> int:
    pos, opt = _opts(argv, {"--unset": "many", "--dry-run": "bool", "--lint-timeout": "one",
                            "--lock-wait": "one", "--json": "bool"})
    if len(pos) < 3 or (rm and len(pos) != 3):
        raise Usage("gmd edge set FILE#ANCHOR VERB TARGET [KEY=VALUE...] | "
                    "gmd edge rm FILE#ANCHOR VERB TARGET")
    ref, verb, target = pos[0], pos[1], _edge_target(pos[2])
    if not re.match(r"^[a-z][a-z0-9-]*$", verb):
        raise Usage(f"VERB is kebab-case; got {verb!r}")
    sets = _parse_kv(pos[3:], _EDGE_KEY_RE, "edge key")
    lt = _number(opt, "--lint-timeout", DEFAULT_LINT_TIMEOUT)
    wait = _number(opt, "--lock-wait", DEFAULT_LOCK_WAIT)
    path, anchor = split_ref(ref)
    if not path.exists():
        raise Usage(f"no such file: {path}")

    def run() -> dict:
        t0 = read_text(path)
        if t0.doc.read_as != "0.2":
            raise Refused('edges with attributes are written in gmd: "0.2" docs')
        h = _heading_node(t0, anchor, "edges")
        lines = list(t0.lines)
        ln = _owned_line(t0, anchor, verb, target)
        own = ()
        if rm:
            if ln is None:
                raise Refused(f"#{anchor} owns no edge rel: {verb} -> {target}")
            out_lines = lines[:ln - 1] + lines[ln:]
            own = (_edge_form(t0.doc.store_owner.get(ln, anchor), verb, target),)
            edge = {"verb": verb, "target": target, "attrs": dict(t0.doc.rel_attrs.get(ln) or {}),
                    "line": ln}
        elif ln is not None:
            cur = list((t0.doc.rel_attrs.get(ln) or {}).items())
            for k in opt["--unset"]:
                cur = [(kk, v) for kk, v in cur if kk != k]
            for k, v in sets:
                if any(kk == k for kk, _v in cur):
                    cur = [(kk, v if kk == k else vv) for kk, vv in cur]
                else:
                    cur.append((k, v))
            tail = _fmt_attrs(cur)
            new = f"rel: {verb} -> {target}" + (f" {{{tail}}}" if tail else "")
            out_lines = lines[:ln - 1] + [new] + lines[ln:]
            edge = {"verb": verb, "target": target, "attrs": dict(cur), "line": ln}
        else:
            tail = _fmt_attrs(sets)
            new = f"rel: {verb} -> {target}" + (f" {{{tail}}}" if tail else "")
            first, last, kind = _run_end(t0, h)
            if kind in ("block", "rels"):
                out_lines = lines[:last] + [new] + lines[last:]
                at = last + 1
            else:
                out_lines = _with_new_paragraph(t0, h, [new])
                at = h + 2
            edge = {"verb": verb, "target": target, "attrs": dict(sets), "line": at}
        res = _computed(t0, _join(t0, out_lines), own_drops=own, lint_timeout=lt,
                        dry=opt["--dry-run"])
        return {"changed": res["changed"], "applied": res["applied"],
                "diff": res.get("diff", ""), "edge": edge,
                **({"graph": res["graph"], "lint": res["lint"]} if "graph" in res else {})}

    if opt["--dry-run"]:
        res = run()
    else:
        with _locked(path, wait):
            res = run()
    _print_result(res, opt["--json"], "edge rm" if rm else "edge set")
    return 0


def cmd_edge_rm(argv: list[str]) -> int:
    return cmd_edge_set(argv, rm=True)


# ---- commands: views (SPEC §10a) ----------------------------------------------------------------

def _rendered_lines(t: Text) -> "tuple[list[str], list[tuple[str, str, str]], list[str]]":
    """(the doc's lines with every renderable view's region replaced by its render, the views
    that could not be rendered as (anchor, code, message), the anchors whose region changed)."""
    refused: list[tuple[str, str, str]] = []
    changed: list[str] = []
    if t.doc.read_as != "0.2":
        for v in t.doc.views:
            refused.append((v.get("owner") or "", "needs-0.2",
                            'a view marker needs `gmd: "0.2"`'))
        return list(t.lines), refused, changed
    lines = list(t.lines)
    shift = 0
    for st in lint.view_status(t.doc):
        v = st["view"]
        if st["code"]:
            refused.append((v.get("owner") or "", st["code"], st["msg"]))
            continue
        region = lint.view_region(t.doc, v)
        if region == st["lines"]:
            continue
        a = v["line"] + shift          # 0-based index of the first region line
        b = v["end"] - 1 + shift       # 0-based index of the end marker
        lines[a:b] = st["lines"]
        shift += len(st["lines"]) - (b - a)
        changed.append(v["owner"])
    return lines, refused, changed


def cmd_view_show(argv: list[str]) -> int:
    pos, _opt = _opts(argv, {})
    if len(pos) != 1:
        raise Usage("gmd view show FILE")
    t = read_text(Path(pos[0]))
    lines, refused, _changed = _rendered_lines(t)
    sys.stdout.write(_join(t, lines).decode("utf-8"))
    for anchor, code, msg in refused:
        print(f"gmd view show: {t.path}#{anchor}: [{code}] {msg}", file=sys.stderr)
    return 1 if refused else 0


def _view_targets(paths: list[str]) -> list[Path]:
    out: list[Path] = []
    for a in paths:
        p = Path(a)
        if p.is_dir():
            root = lint._repo_root(p.resolve())
            ignore = (lint.load_config(root).get("ignore") or []) if root else []
            out.extend(lint.collect_files([a], ignore))
        elif p.is_file():
            out.append(p)
        else:
            raise Usage(f"no such path: {a}")
    return out


def cmd_view_render(argv: list[str]) -> int:
    pos, opt = _opts(argv, {"--dry-run": "bool", "--lock-wait": "one",
                            "--lint-timeout": "one"})
    if not pos:
        raise Usage("gmd view render PATH... [--dry-run] [--lock-wait S]")
    wait = _number(opt, "--lock-wait", DEFAULT_LOCK_WAIT)
    lt = _number(opt, "--lint-timeout", DEFAULT_LINT_TIMEOUT)
    refusals = 0
    for f in _view_targets(pos):
        try:
            peek, _i = lint.parse_doc(f)
        except Exception:  # noqa: BLE001 -- lint names a file it cannot parse; not a view doc
            continue
        if peek.gmd_version is None or not peek.views:
            continue

        def run(dry: bool) -> "tuple[list[str], list[tuple[str, str, str]]]":
            t0 = read_text(f)
            lines, refused, changed = _rendered_lines(t0)
            if changed and not dry:
                _computed(t0, _join(t0, lines), lint_timeout=lt, dry=False)
            return changed, refused

        try:
            if opt["--dry-run"]:
                changed, refused = run(True)
            else:
                lint._DOC_CACHE.clear()
                with _locked(f, wait):
                    changed, refused = run(False)
        except Refused as e:
            print(f"gmd view render: refused {f}: {e}")
            refusals += 1
            continue
        for anchor in changed:
            print(f"rendered {f}#{anchor}" + (" (dry run: nothing written)"
                                              if opt["--dry-run"] else ""))
        for anchor, code, msg in refused:
            print(f"gmd view render: refused {f}#{anchor}: [{code}] {msg}")
            refusals += 1
    return 1 if refusals else 0


COMMANDS = {
    ("section", "get"): cmd_section_get,
    ("attr", "get"): cmd_attr_get,
    ("edge", "get"): cmd_edge_get,
    ("section", "set"): cmd_section_set,
    ("attr", "set"): cmd_attr_set,
    ("edge", "set"): cmd_edge_set,
    ("edge", "rm"): cmd_edge_rm,
    ("view", "render"): cmd_view_render,
    ("view", "show"): cmd_view_show,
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
